import io
import uuid

from fastapi import APIRouter, BackgroundTasks, UploadFile, File, Form, HTTPException

from src import db, validator, logger
from src.utils import parse_json_from_text
from src.utils.saving import list_pipeline_images, list_pipeline_tables, list_pipeline_matrices
from src.utils.upload import _read_upload
from src.service.pipelines import _run_v3, _run_v6, _run_vision

router = APIRouter(prefix="/requests", tags=["requests"])

_EMPTY_OCR_PIPELINE = {
    "ocr_text": None, "extracted_fields": None, "confidence": None,
    "needs_llm": None, "images": [],
}
_EMPTY_OCR_V6_PIPELINE = {**_EMPTY_OCR_PIPELINE, "tables": []}


async def _run_pipeline_background(request_id: str, doc_type: str, pages: list[tuple[bytes, str]]):
    """Runs after the response has already gone back to the client — BackgroundTasks
    silently drops exceptions (they never reach the caller), so this must catch its
    own failures and record them, or a crashed pipeline would leave status='processing'
    forever and a polling client would wait indefinitely."""
    def _copies() -> list[UploadFile]:
        return [UploadFile(file=io.BytesIO(page_bytes), filename=page_name) for page_bytes, page_name in pages]

    try:
        # await _run_v3(request_id, doc_type, _copies())
        await _run_v6(request_id, doc_type, _copies())
        # await _run_vision(request_id, doc_type, _copies())
        db.set_request_status(request_id, "done")
    except Exception as e:
        logger.exception("PIPELINE BACKGROUND TASK FAILED  request_id=%s", request_id)
        db.set_request_status(request_id, "failed", str(e))


@router.post("")
async def create_and_run_analysis(
    background_tasks: BackgroundTasks,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
):
    request_id = str(uuid.uuid4())
    db.insert_request(request_id)  # status='processing'

    # Must read the upload now — the UploadFile's underlying stream is not
    # guaranteed to survive once this response returns and the background task runs.
    pages = await _read_upload(file)

    background_tasks.add_task(_run_pipeline_background, request_id, doc_type, pages)
    return {"request_id": request_id, "status": "processing"}


@router.get("/{request_id}/analyses")
def get_request_analyses(request_id: str):
    """Full breakdown for one request across all 3 pipelines: v3/v6 include every
    step/crop image saved during their run; vision LLM returns only the JSON it produced.
    `status` tells a polling client whether to keep polling — while the background
    task is still running there may be no ocr_results row yet, which is not an error."""
    req = db.get_request(request_id)
    if not req:
        raise HTTPException(404, "Request not found")

    record = db.get_ocr_result(request_id)
    if not record:
        return {
            "request_id":    request_id,
            "status":        req["status"],
            "error_message": req.get("error_message"),
            "doc_type":      None,
            "updated_at":    None,
            "ocr_v3":        _EMPTY_OCR_PIPELINE,
            "ocr_v6":        _EMPTY_OCR_V6_PIPELINE,
            "vision_llm":    {},
        }

    vision_json = {}
    if record.get("vision_llm_response"):
        vision_json = parse_json_from_text(record["vision_llm_response"])

    return {
        "request_id":    request_id,
        "status":        req["status"],
        "error_message": req.get("error_message"),
        "doc_type":      record["doc_type"],
        "updated_at":    record.get("updated_at"),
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


@router.post("/{request_id}/validate")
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
