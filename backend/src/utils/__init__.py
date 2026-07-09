import json
import re
import yaml
from functools import lru_cache
from pathlib import Path

from src.constants import DOC_TYPES

_PROMPTS_PATH       = Path(__file__).parent.parent / "params" / "prompts.yaml"
_VISION_PROMPT_PATH = Path(__file__).parent.parent / "params" / "vision_prompt.yaml"


@lru_cache(maxsize=1)
def _load_yaml() -> dict:
    return yaml.safe_load(_PROMPTS_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_vision_yaml() -> dict:
    return yaml.safe_load(_VISION_PROMPT_PATH.read_text(encoding="utf-8"))


def load_prompt(key: str, ocr_text: str) -> str:
    data   = _load_yaml()
    config = data.get(key)
    if config is None:
        raise KeyError(f"No prompt config for key '{key}'. Available: {[k for k in data if not k.startswith('_')]}")

    rules       = data.get("_common", {}).get("rules", [])
    rules_block = "\n".join(f"- {r}" for r in rules)
    structure   = config.get("structure", "").strip()
    structure_section = f"\nDocument structure:\n{structure}\n" if structure else "\n"

    json_schema = config.get("json_schema")
    if json_schema:
        schema_str    = json.dumps(json_schema, indent=2)
        extract_block = (
            f"Return ONLY a JSON object that matches this schema exactly.\n"
            f"Fill every field you find in the OCR text. Preserve nested objects and arrays.\n"
            f"Schema:\n{schema_str}"
        )
    else:
        fields_block  = "\n".join(f"  - {f}" for f in config["fields"])
        extract_block = (
            f"Extract the following fields from the OCR text below.\n"
            f"Return ONLY a JSON object with these exact keys:\n"
            f"{fields_block}"
        )

    return (
        f"{structure_section}\n"
        f"{extract_block}\n\n"
        f"Rules:\n{rules_block}\n\n"
        f"OCR text:\n{ocr_text}"
    )


def load_vision_prompt(doc_type_hint: str = "") -> str:
    config = _load_vision_yaml()

    instruction = config["instruction"].replace(
        "{{doc_type_list}}",
        ", ".join(sorted(DOC_TYPES))
    ).replace(
        "{{doc_type_hint}}",
        doc_type_hint or "unknown"
    )
    schema_str  = json.dumps(config["json_schema"], indent=2, ensure_ascii=False)
    rules_block = "\n".join(f"- {r}" for r in config["rules"])

    return (
        f"{instruction}\n\n"
        f"Return a JSON object matching this schema exactly:\n{schema_str}\n\n"
        f"Rules:\n{rules_block}"
    )


def parse_llm_json(response: str) -> dict:
    text = response.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text.strip())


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


def parse_json_from_text(text: str) -> dict:
    """Robustly extract a JSON object from LLM output that may contain reasoning-model
    prose or leaked JSON-shaped fragments around the real answer (e.g. <think> blocks)."""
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
