import json
import re
import yaml
from functools import lru_cache
from pathlib import Path

_PROMPTS_PATH = Path(__file__).parent.parent / "params" / "prompts.yaml"


@lru_cache(maxsize=1)
def _load_yaml() -> dict:
    return yaml.safe_load(_PROMPTS_PATH.read_text(encoding="utf-8"))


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


def parse_llm_json(response: str) -> dict:
    text = response.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text.strip())
