import asyncio
import logging
import shutil
from pathlib import Path

from fastapi import UploadFile, HTTPException
from paddleocr import PaddleOCR

from src import db
from src.constants import DATA_PATH, DOC_TYPES
from src.extractor import detect_doc_type
from src.service.stage_2_preprocessing import detect_and_crop_document
from src.service.stage_4_ocr import run_ocr
from src.service.stage_5_extraction import extract_fields
from src.utils.saving import ocr_result_dir

logger = logging.getLogger(__name__)

_PIPELINE = "v3"
_ocr_lock = asyncio.Lock()


async def run_paddleocr_v3_pipeline(
    request_id: str,
    doc_type: str,
    file: UploadFile,
    ocr_engine: PaddleOCR,
):
    if not db.get_request(request_id):
        raise HTTPException(404, "Request not found")
    if doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of: {sorted(DOC_TYPES)}")

    logger.info("UPLOAD  %s  file=%s  doc_type=%s", request_id, file.filename, doc_type)

    folder = DATA_PATH / request_id
    folder.mkdir(exist_ok=True)
    ext = Path(file.filename).suffix if file.filename else ".jpg"
    image_path = folder / f"document{ext}"

    with open(image_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Shared front-end: preprocess + YOLO detect/crop + save, identical across pipelines
    pre_results = await detect_and_crop_document(request_id, str(image_path), _PIPELINE)

    # OCR each preprocessed crop — serialized by lock, scheduled concurrently.
    # Saves PaddleOCR's own result visualization + raw text/bbox/score matrix per crop.
    async def _ocr_crop(pre, idx: int):
        async with _ocr_lock:
            return await run_ocr(
                ocr_engine, pre.image,
                save_dir=str(ocr_result_dir(request_id, _PIPELINE, idx)),
            )

    ocr_results = await asyncio.gather(
        *[_ocr_crop(p, i) for i, p in enumerate(pre_results)]
    )

    # Accumulate text from all crops
    combined_text = "\n".join(r.full_text for r in ocr_results if r.full_text.strip())
    avg_conf      = sum(r.confidence for r in ocr_results) / len(ocr_results)
    total_lines   = sum(len(r.lines) for r in ocr_results)
    needs_llm     = not combined_text.strip() or avg_conf < 0.75
    logger.info("OCR  crops=%d  lines=%d  conf=%.3f  needs_llm=%s",
                len(ocr_results), total_lines, avg_conf, needs_llm)

    # Doc type detection + LLM extraction on combined text
    detected_type = detect_doc_type(combined_text, doc_type_hint=doc_type)
    fields = await extract_fields(detected_type, combined_text)
    logger.info("EXTRACT  type=%s  fields=%s",
                fields.get("document_type"),
                {k: v for k, v in fields.items() if k != "document_type" and v})

    db.upsert_ocr_result_v3(
        request_id=request_id,
        doc_type=doc_type,
        raw_text=combined_text,
        extracted_fields=fields,
        confidence=avg_conf,
        needs_llm=needs_llm,
    )

    display_fields = {k: v for k, v in fields.items() if k != "document_type" and v}

    return {
        "request_id":      request_id,
        "doc_type":        doc_type,
        "confidence":      round(avg_conf, 3),
        "needs_llm":       needs_llm,
        "lines_detected":  total_lines,
        "extracted_fields": display_fields,
    }
