from difflib import SequenceMatcher


def _normalize(value: str) -> str:
    return str(value).lower().strip().replace(" ", "").replace("-", "").replace("/", "")


def _score(ocr_val: str, user_val: str) -> float:
    a = _normalize(ocr_val)
    b = _normalize(user_val)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return round(SequenceMatcher(None, a, b).ratio(), 3)


def validate_fields(extracted: dict, user_fields: dict) -> dict:
    results = {}
    total_score = 0.0

    for key, user_val in user_fields.items():
        ocr_val = extracted.get(key)

        if ocr_val is None:
            results[key] = {
                "status": "not_found_in_ocr",
                "score": 0.0,
                "ocr_value": None,
                "user_value": user_val,
            }
        else:
            score = _score(str(ocr_val), str(user_val))
            total_score += score
            status = "match" if score >= 0.9 else "partial" if score >= 0.6 else "mismatch"
            results[key] = {
                "status": status,
                "score": score,
                "ocr_value": ocr_val,
                "user_value": user_val,
            }

    n = len(user_fields)
    overall = round(total_score / n, 3) if n else 0.0

    return {
        "overall_accuracy": overall,
        "overall_precision": overall,
        "fields": results,
    }
