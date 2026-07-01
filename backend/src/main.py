import asyncio
import uuid
import shutil
import numpy as np
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src import db, validator, logger
from src.extractor import detect_doc_type
from src.stages.stage_2_preprocessing import preprocess_before_detection, preprocess_after_crop
from src.stages.stage_3_qualitygate import run_quality_gate
from src.stages.stage_4_ocr import load_ocr_engine, run_ocr
from src.stages.stage_5_extraction import extract_fields
from src.utils.object_detection import detector
from src.utils.saving import full_steps_dir, save_crop, crop_steps_dir, crop_preprocessed_path, detection_vis_path


DATA_PATH = Path(__file__).parent.parent / "data"
DATA_PATH.mkdir(exist_ok=True)

DOC_TYPES = {
    "passport", "driving_licence", "pan", "other",
    "commercial_invoice", "packing_list", "bill_of_lading",
    "certificate_of_origin", "bill_of_entry",
}

ocr_engine = None
_ocr_lock  = asyncio.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ocr_engine
    db.init_db()
    logger.info("Loading OCR engine...")
    ocr_engine = load_ocr_engine()
    logger.info("OCR engine ready")
    yield


app = FastAPI(title="OCR Validation API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/requests")
def list_requests():
    return db.list_requests()


@app.post("/requests")
def create_request():
    request_id = str(uuid.uuid4())
    db.insert_request(request_id)
    return {"request_id": request_id}


@app.post("/requests/{request_id}/upload")
async def upload_image(
    request_id: str,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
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

    # # Quality gate — moved to after cropping
    # quality = run_quality_gate(pre_full.image, verbose=False)
    # logger.debug("QUALITY  passed=%s  action=%s  scores=%s", quality.passed, quality.action, quality.scores)
    # if not quality.passed:
    #     logger.warning("QUALITY REJECTED  %s  errors=%s", request_id, [e.message for e in quality.errors])
    #     raise HTTPException(422, {"message": "Image quality check failed", "errors": [i.message for i in quality.errors]})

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


@app.post("/requests/{request_id}/validate")
def validate_document(request_id: str, body: dict):
    ocr_record = db.get_ocr_result(request_id)
    if not ocr_record:
        raise HTTPException(404, "No OCR result found for this request — upload an image first")

    user_fields = body.get("fields", {})
    if not user_fields:
        raise HTTPException(400, "Provide 'fields' in the request body to validate")

    result = validator.validate_fields(ocr_record["extracted_fields"], user_fields)
    logger.info("VALIDATE  %s  accuracy=%.2f", request_id, result.get("overall_accuracy", 0))
    result["request_id"] = request_id
    result["doc_type"]   = ocr_record["doc_type"]
    return result


def main():
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
