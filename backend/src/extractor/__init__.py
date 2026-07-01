import re
from src import logger

_VALID_TYPES = {
    "pan", "passport", "driving_licence", "other",
    "commercial_invoice", "packing_list", "bill_of_lading",
    "certificate_of_origin", "bill_of_entry",
}


def detect_doc_type(ocr_text: str, doc_type_hint: str = "") -> str:
    upper = ocr_text.upper()

    if re.search(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", upper):
        return "pan"

    if re.search(r"\b[A-PR-WY-Z][0-9]{7}\b", upper):
        return "passport"

    if re.search(r"\b[A-Z]{2}[0-9]{2}[\s\-]?[0-9]{4}[\s\-]?[0-9]{7}\b", upper):
        return "driving_licence"

    if doc_type_hint in _VALID_TYPES:
        logger.warning("OCR pattern detect failed — using hint '%s'", doc_type_hint)
        return doc_type_hint

    logger.warning("OCR pattern detect failed — defaulting to 'other'. preview=%r", ocr_text[:120])
    return "other"
