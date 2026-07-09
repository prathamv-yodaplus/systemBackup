import asyncio
import logging
import shutil
from pathlib import Path

from fastapi import UploadFile, HTTPException

from src import db
from src.constants import DATA_PATH, DOC_TYPES
from src.adapters.llm_adapters.vision_llm import vision_adapter
from src.utils import load_vision_prompt, parse_json_from_text

logger = logging.getLogger(__name__)


async def run_visionllm_pipeline(
    request_id: str,
    doc_type: str,
    pages: list[UploadFile],
):
    """pages holds one entry per PDF page (or a single entry for a plain image).
    Unlike the OCR pipelines, there is no per-page OCR step to merge — every
    page's image is saved, then all of them are sent to the vision model together
    in one call, so it reasons over the whole document at once and returns one
    structured result."""
    if not db.get_request(request_id):
        raise HTTPException(404, "Request not found")
    if doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of: {sorted(DOC_TYPES)}")

    logger.info("VISION UPLOAD  %s  pages=%d  doc_type=%s", request_id, len(pages), doc_type)

    image_paths = []
    for page_idx, file in enumerate(pages):
        folder = DATA_PATH / request_id / f"page_{page_idx:02d}"
        folder.mkdir(parents=True, exist_ok=True)
        ext = Path(file.filename).suffix if file.filename else ".jpg"
        image_path = folder / f"document{ext}"

        with open(image_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        image_paths.append(image_path)

    prompt   = load_vision_prompt(doc_type)
    response = ""
    logger.debug("VISION extract  doc_type=%s  pages=%d", doc_type, len(image_paths))

    try:
        response = await asyncio.to_thread(vision_adapter.ask, prompt, image_paths)
        logger.debug("VISION raw response:\n%s", response)
        result = parse_json_from_text(response)
    except Exception as e:
        logger.warning("Vision LLM call failed  error=%s", e)
        result = {}

    if not result:
        logger.warning("Vision LLM returned no parseable JSON  doc_type=%s\nFULL RESPONSE:\n%s", doc_type, response)

    detected_type   = result.get("detected_doc_type", "")
    hint_confidence = float(result.get("hint_confidence") or 0.0)
    fields          = result.get("fields", {})
    fields["document_type"] = doc_type.upper()

    logger.info("VISION EXTRACT  hint=%s  detected=%s  hint_confidence=%.3f  fields=%s",
                doc_type, detected_type, hint_confidence,
                {k: v for k, v in fields.items() if k != "document_type" and v})

    db.upsert_vision_llm_result(
        request_id=request_id,
        doc_type=doc_type,
        raw_response=response,
        extracted_fields=fields,
    )

    display_fields = {k: v for k, v in fields.items() if k != "document_type" and v}

    return {
        "request_id":        request_id,
        "doc_type":          doc_type,
        "detected_doc_type": detected_type,
        "hint_confidence":   round(hint_confidence, 3),
        "pages":             len(pages),
        "extracted_fields":  display_fields,
    }
