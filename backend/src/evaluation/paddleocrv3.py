import asyncio
import logging
import shutil
from pathlib import Path

import numpy as np
from fastapi import UploadFile, HTTPException
from paddleocr import PaddleOCR

from src import db
from src.constants import DATA_PATH, DOC_TYPES
from src.extractor import detect_doc_type
from src.service.stage_2_preprocessing import preprocess_before_detection, preprocess_after_crop
from src.service.stage_4_ocr import run_ocr
from src.service.stage_5_extraction import extract_fields
from src.utils.object_detection import detector
from src.utils.saving import full_steps_dir, save_crop, crop_steps_dir, crop_preprocessed_path, detection_vis_path

logger = logging.getLogger(__name__)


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

    # Stage A — pre-detection: rotate + deskew on full image, saved to steps/
    pre_full = await asyncio.to_thread(
        preprocess_before_detection,
        source=str(image_path),
        save_dir=str(full_steps_dir(request_id)),
    )
    logger.debug("PREPROCESS_FULL  steps=%s  shape=%s→%s  time=%dms",
                 pre_full.steps_applied, pre_full.input_shape, pre_full.output_shape, pre_full.total_ms)

    # Object detection — YOLO annotated image saved automatically via save_path
    detections = await asyncio.to_thread(
        detector.detect, pre_full.image,
        str(detection_vis_path(request_id)),
    )
    boxes      = detector.filter_detections(detections)
    yolo_crops = detector.crop_objects(pre_full.image, boxes)
    crops      = [pre_full.image] + yolo_crops  # crop_000 is always the full image
    logger.info("DETECT  objects=%d  yolo_crops=%d  total_crops=%d", len(boxes), len(yolo_crops), len(crops))

    # Save raw crops
    for i, crop in enumerate(crops):
        save_crop(request_id, i, crop)

    # Stage B — per-crop: grayscale + CLAHE on each crop, each in its own subfolder
    async def _preprocess_crop(crop_img: np.ndarray, idx: int):
        return await asyncio.to_thread(
            preprocess_after_crop,
            source=crop_img,
            save_dir=str(crop_steps_dir(request_id, idx)),
            save_output=True,
            output_path=str(crop_preprocessed_path(request_id, idx)),
        )

    pre_results = await asyncio.gather(*[_preprocess_crop(c, i) for i, c in enumerate(crops)])
    logger.debug("PREPROCESS  crops=%d", len(pre_results))

    # OCR each preprocessed crop — serialized by lock, scheduled concurrently
    async def _ocr_crop(pre):
        async with _ocr_lock:
            return await run_ocr(ocr_engine, pre.image)

    ocr_results = await asyncio.gather(*[_ocr_crop(p) for p in pre_results])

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

    db.insert_ocr_result(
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
