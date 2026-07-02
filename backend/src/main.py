import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src import db, validator, logger
from src.service.stage_4_ocr import load_ocr_engine
from src.evaluation import run_paddleocr_v3_pipeline


ocr_engine = None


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
    return await run_paddleocr_v3_pipeline(
        request_id=request_id,
        doc_type=doc_type,
        file=file,
        ocr_engine=ocr_engine,
    )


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
