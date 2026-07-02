import asyncio
import json
import re
from src.adapters.llm_adapters.llm import adapter
from src.utils import load_prompt
from src import logger

# Relationship label pattern — anything after these belongs in father_name, not name
_TRADE_DOC_TYPES = frozenset({
    "commercial_invoice", "packing_list", "bill_of_lading",
    "certificate_of_origin", "bill_of_entry",
})

_REL_SUFFIX = re.compile(
    r'[,\s]+(?:s/o|d/o|w/o|s/w/d|h/o|son of|daughter of|wife of|husband of)[:\s]+.+',
    re.IGNORECASE,
)
# Standalone relationship prefix at the start of a value (e.g. "S/O RAMESH")
_REL_PREFIX = re.compile(
    r'^(?:s/o|d/o|w/o|s/w/d|h/o)[:\s]+',
    re.IGNORECASE,
)


def _extract_relation(name_value: str) -> tuple[str, str]:
    """
    Split a name string that accidentally contains a relationship clause.
    e.g. "SHIVANI DOKHORIA, S/W/D SATISH KUMAR" → ("SHIVANI DOKHORIA", "SATISH KUMAR")
    Returns (clean_name, relation_name). relation_name is "" if nothing found.
    """
    m = _REL_SUFFIX.search(name_value)
    if m:
        clean = name_value[:m.start()].strip().strip(',').strip()
        relation_part = name_value[m.start():]
        relation_name = _REL_PREFIX.sub('', relation_part.strip().lstrip(',').strip()).strip()
        return clean, relation_name
    return name_value.strip(), ""


def _to_str(value) -> str:
    """Flatten any LLM field value to a plain string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        # e.g. {"first": "SHIVANI", "last": "DOKHORIA"} → "SHIVANI DOKHORIA"
        return " ".join(str(v) for v in value.values() if v)
    if isinstance(value, list):
        return " ".join(str(v) for v in value if v)
    return str(value)


def _guard_fields(fields: dict, doc_type: str = "") -> dict:
    """Post-process LLM output to enforce field separation rules.

    Trade documents: preserve nested dicts/lists (exporter, line_items, additional_fields, etc.).
    Identity documents: flatten all values to strings and apply name/father_name relationship guards.
    """
    if doc_type in _TRADE_DOC_TYPES:
        scalar_fields: dict = {}
        nested_fields: dict = {}
        for k, v in fields.items():
            if isinstance(v, (dict, list)):
                nested_fields[k] = v
            else:
                scalar_fields[k] = _to_str(v)
        return {**scalar_fields, **nested_fields}

    # Identity documents — flatten everything and apply relationship guards
    fields = {k: _to_str(v) for k, v in fields.items()}

    name = fields.get("name", "")
    if name:
        clean_name, relation = _extract_relation(name)
        fields["name"] = clean_name
        if relation and "father_name" in fields and not fields.get("father_name"):
            fields["father_name"] = relation
            logger.debug("GUARD: moved relation '%s' from name → father_name", relation)

    father = fields.get("father_name", "")
    if father:
        fields["father_name"] = _REL_PREFIX.sub('', father).strip()

    return fields


def _iter_balanced_objects(text: str):
    """Yield every substring of text that is a balanced {...} span, in order."""
    depth = 0
    start = -1
    in_string = False
    escape = False
    for i, ch in enumerate(text):
        if in_string:
            if escape:
                escape = False
            elif ch == '\\':
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}':
            if depth > 0:
                depth -= 1
                if depth == 0 and start != -1:
                    yield text[start:i + 1]


def _parse_json_safe(text: str) -> dict:
    # Try 1: direct parse (adapter already stripped fences/<think> blocks)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try 2: scan for balanced { ... } spans and use the last one that parses.
    # Reasoning models can leak JSON-shaped fragments into surrounding prose,
    # so naive first-'{'/last-'}' slicing can span across unrelated text.
    candidate = {}
    for obj in _iter_balanced_objects(text):
        try:
            candidate = json.loads(obj)
        except json.JSONDecodeError:
            continue
    return candidate


async def extract_fields(doc_type: str, ocr_text: str) -> dict:
    prompt   = load_prompt(doc_type, ocr_text)
    response = ""
    logger.debug("LLM extract  doc_type=%s  ocr_len=%d", doc_type, len(ocr_text))

    try:
        response = await asyncio.to_thread(adapter.ask, prompt)
        logger.debug("LLM raw response:\n%s", response)
        fields = _parse_json_safe(response)
    except Exception as e:
        logger.warning("LLM call failed  error=%s", e)
        fields = {}

    if not fields:
        logger.warning("LLM returned no parseable fields  doc_type=%s\nFULL RESPONSE:\n%s", doc_type, response)

    fields = _guard_fields(fields, doc_type)
    fields["document_type"] = doc_type.upper()
    return fields
