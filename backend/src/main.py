import gc
import io
import time
import uuid
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src import db, validator, logger
from src.constants import DATA_PATH
from src.service.stage_4_ocr import load_ocr_engine
from src.adapters.ocr_adapters.paddle_ocr import load_structure_engine
from src.utils import parse_json_from_text
from src.utils.saving import list_pipeline_images, list_pipeline_tables, list_pipeline_matrices
from src.evaluation import run_paddleocr_v3_pipeline, run_paddleocr_v6_pipeline, run_visionllm_pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="OCR Validation API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serves every saved step/crop image under data/{request_id}/{pipeline}/... at /files/...
app.mount("/files", StaticFiles(directory=str(DATA_PATH)), name="files")


# v3 (PaddleOCR) and v6 (PP-StructureV3) are both heavy — loading both at once
# (as this used to do in `lifespan`) was pushing memory high enough to crash.
# Neither is kept resident anymore: each is loaded fresh, used, then torn down
# before the next one loads, so at most one heavy engine exists at a time.

async def _run_v3(request_id: str, doc_type: str, file: UploadFile):
    t0 = time.time()
    engine = await asyncio.to_thread(load_ocr_engine)
    try:
        result = await run_paddleocr_v3_pipeline(
            request_id=request_id, doc_type=doc_type, file=file, ocr_engine=engine,
        )
    finally:
        engine.close()
        del engine
        gc.collect()
    logger.info("V3 PIPELINE  total_time=%dms", int((time.time() - t0) * 1000))
    return result


async def _run_v6(request_id: str, doc_type: str, file: UploadFile):
    t0 = time.time()
    engine = await asyncio.to_thread(load_structure_engine)
    try:
        result = await run_paddleocr_v6_pipeline(
            request_id=request_id, doc_type=doc_type, file=file, structure_engine=engine,
        )
    finally:
        engine.close()
        del engine
        gc.collect()
    logger.info("V6 PIPELINE  total_time=%dms", int((time.time() - t0) * 1000))
    return result


async def _run_vision(request_id: str, doc_type: str, file: UploadFile):
    # No local model to load/release — this is just an HTTP call to the vision LLM server.
    t0 = time.time()
    result = await run_visionllm_pipeline(request_id=request_id, doc_type=doc_type, file=file)
    logger.info("VISION PIPELINE  total_time=%dms", int((time.time() - t0) * 1000))
    return result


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
    return await _run_v3(request_id, doc_type, file)


@app.post("/requests/{request_id}/result-analyses")
async def analyze_all_pipelines(
    request_id: str,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
):
    """Testing endpoint — runs v3, then v6, then vision SEQUENTIALLY (not in
    parallel) so v3 and v6's engines are never resident in memory at the same time."""
    file_bytes = await file.read()

    def _copy() -> UploadFile:
        return UploadFile(file=io.BytesIO(file_bytes), filename=file.filename)

    t0 = time.time()
    await _run_v3(request_id, doc_type, _copy())
    await _run_v6(request_id, doc_type, _copy())
    await _run_vision(request_id, doc_type, _copy())
    logger.info("RESULT-ANALYSES  %s  total_time=%dms", request_id, int((time.time() - t0) * 1000))

    return get_request_analyses(request_id)


@app.get("/analyses")
def list_analyses():
    """History — one summary row per request across all pipelines that have run."""
    return db.list_analyses()


@app.get("/requests/{request_id}/analyses")
def get_request_analyses(request_id: str):
    """Full breakdown for one request across all 3 pipelines: v3/v6 include every
    step/crop image saved during their run; vision LLM returns only the JSON it produced."""
    if not db.get_request(request_id):
        raise HTTPException(404, "Request not found")

    record = db.get_ocr_result(request_id)
    if not record:
        raise HTTPException(404, "No analysis found for this request — upload an image first")

    vision_json = {}
    if record.get("vision_llm_response"):
        vision_json = parse_json_from_text(record["vision_llm_response"])

    return {
        "request_id": request_id,
        "doc_type":   record["doc_type"],
        "updated_at": record.get("updated_at"),
        "ocr_v3": {
            "ocr_text":         record.get("ocr_text_v3"),
            "extracted_fields": record.get("extracted_fields_v3"),
            "confidence":       record.get("confidence_v3"),
            "needs_llm":        record.get("needs_llm_v3"),
            "images":           list_pipeline_images(request_id, "v3"),
            "matrices":         list_pipeline_matrices(request_id, "v3"),
        },
        "ocr_v6": {
            "ocr_text":         record.get("ocr_text_v6"),
            "extracted_fields": record.get("extracted_fields_v6"),
            "confidence":       record.get("confidence_v6"),
            "needs_llm":        record.get("needs_llm_v6"),
            "images":           list_pipeline_images(request_id, "v6"),
            "tables":           list_pipeline_tables(request_id, "v6"),
            "matrices":         list_pipeline_matrices(request_id, "v6"),
        },
        "vision_llm": vision_json,
    }


@app.post("/requests/{request_id}/validate")
def validate_document(request_id: str, body: dict):
    ocr_record = db.get_ocr_result(request_id)
    if not ocr_record:
        raise HTTPException(404, "No OCR result found for this request — upload an image first")

    user_fields = body.get("fields", {})
    if not user_fields:
        raise HTTPException(400, "Provide 'fields' in the request body to validate")

    # Validate against whichever pipeline(s) actually ran for this request —
    # v3 (the live upload path) first, then v6/vision if that's what was used instead.
    extracted_fields = (
        ocr_record.get("extracted_fields_v3")
        or ocr_record.get("extracted_fields_v6")
        or ocr_record.get("vision_llm_fields")
        or {}
    )
    result = validator.validate_fields(extracted_fields, user_fields)
    logger.info("VALIDATE  %s  accuracy=%.2f", request_id, result.get("overall_accuracy", 0))
    result["request_id"] = request_id
    result["doc_type"]   = ocr_record["doc_type"]
    return result


def main():
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
