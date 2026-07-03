import asyncio
import logging
import shutil
from pathlib import Path

from fastapi import UploadFile, HTTPException
from paddleocr import PPStructureV3

from src import db
from src.constants import DATA_PATH, DOC_TYPES
from src.extractor import detect_doc_type
from src.service.stage_2_preprocessing import detect_and_crop_document
from src.service.stage_5_extraction import extract_fields
from src.adapters.ocr_adapters.paddle_ocr import run_structure_ocr
from src.utils.saving import ocr_result_dir, table_html_path, save_table_html

logger = logging.getLogger(__name__)

_PIPELINE = "v6"
_structure_lock = asyncio.Lock()


async def run_paddleocr_v6_pipeline(
    request_id: str,
    doc_type: str,
    file: UploadFile,
    structure_engine: PPStructureV3,
):
    if not db.get_request(request_id):
        raise HTTPException(404, "Request not found")
    if doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of: {sorted(DOC_TYPES)}")

    logger.info("V6 UPLOAD  %s  file=%s  doc_type=%s", request_id, file.filename, doc_type)

    folder = DATA_PATH / request_id
    folder.mkdir(exist_ok=True)
    ext = Path(file.filename).suffix if file.filename else ".jpg"
    image_path = folder / f"document{ext}"

    with open(image_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Shared front-end: same YOLO detect/crop as v3 — isolates the document from
    # background clutter before OCR — saved separately under data/{request_id}/v6/
    pre_results = await detect_and_crop_document(request_id, str(image_path), _PIPELINE)

    # Structure OCR each preprocessed crop — serialized by lock (engine isn't
    # thread-safe for concurrent predict() calls), scheduled concurrently.
    # Saves PP-StructureV3's own visualizations + raw result matrix (JSON) and
    # each detected table's HTML per crop, so v6 has distinctive tracked artifacts
    # beyond the preprocessing/crop steps it shares with v3.
    async def _structure_crop(pre, idx: int):
        async with _structure_lock:
            result = await asyncio.to_thread(
                run_structure_ocr, structure_engine, pre.image,
                str(ocr_result_dir(request_id, _PIPELINE, idx)),
            )
        for table_idx, table in enumerate(result.tables):
            if table.table_html:
                save_table_html(
                    table_html_path(request_id, _PIPELINE, idx, table_idx),
                    table.table_html,
                )
        return result

    structure_results = await asyncio.gather(
        *[_structure_crop(p, i) for i, p in enumerate(pre_results)]
    )

    # Accumulate across crops
    combined_text = "\n".join(r.full_text for r in structure_results if r.full_text.strip())
    confidences   = [r.confidence for r in structure_results if r.regions]
    avg_conf      = sum(confidences) / len(confidences) if confidences else 0.0
    total_regions = sum(len(r.regions) for r in structure_results)
    total_tables  = sum(len(r.tables) for r in structure_results)
    needs_llm     = not combined_text.strip() or avg_conf < 0.75
    logger.info("V6 STRUCTURE  crops=%d  regions=%d  tables=%d  conf=%.3f  needs_llm=%s",
                len(structure_results), total_regions, total_tables, avg_conf, needs_llm)

    # Doc type detection + LLM extraction on the structured text — same text-LLM path v3 uses
    detected_type = detect_doc_type(combined_text, doc_type_hint=doc_type)
    fields = await extract_fields(detected_type, combined_text)
    logger.info("V6 EXTRACT  type=%s  fields=%s",
                fields.get("document_type"),
                {k: v for k, v in fields.items() if k != "document_type" and v})

    db.upsert_ocr_result_v6(
        request_id=request_id,
        doc_type=doc_type,
        raw_text=combined_text,
        extracted_fields=fields,
        confidence=avg_conf,
        needs_llm=needs_llm,
    )

    display_fields = {k: v for k, v in fields.items() if k != "document_type" and v}

    return {
        "request_id":       request_id,
        "doc_type":         doc_type,
        "confidence":       round(avg_conf, 3),
        "needs_llm":        needs_llm,
        "regions_detected": total_regions,
        "tables_detected":  total_tables,
        "extracted_fields": display_fields,
    }
