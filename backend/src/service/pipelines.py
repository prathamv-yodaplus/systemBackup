import gc
import asyncio
import time
import logging
from fastapi import UploadFile
from src.service.stage_4_ocr import load_ocr_engine
from src.adapters.ocr_adapters.paddle_ocr import load_structure_engine
from src.evaluation import run_paddleocr_v3_pipeline, run_paddleocr_v6_pipeline, run_visionllm_pipeline


logger=logging.getLogger(__name__)


async def _run_v3(request_id: str, doc_type: str, pages: list[UploadFile]):
    t0 = time.time()
    engine = await asyncio.to_thread(load_ocr_engine)
    try:
        result = await run_paddleocr_v3_pipeline(
            request_id=request_id, doc_type=doc_type, pages=pages, ocr_engine=engine,
        )
    finally:
        engine.close()
        del engine
        gc.collect()
    logger.info("V3 PIPELINE  total_time=%dms", int((time.time() - t0) * 1000))
    return result


async def _run_v6(request_id: str, doc_type: str, pages: list[UploadFile]):
    t0 = time.time()
    engine = await asyncio.to_thread(load_structure_engine)
    try:
        result = await run_paddleocr_v6_pipeline(
            request_id=request_id, doc_type=doc_type, pages=pages, structure_engine=engine,
        )
    finally:
        engine.close()
        del engine
        gc.collect()
    logger.info("V6 PIPELINE  total_time=%dms", int((time.time() - t0) * 1000))
    return result


async def _run_vision(request_id: str, doc_type: str, pages: list[UploadFile]):
    # No local model to load/release — this is just an HTTP call to the vision LLM server.
    t0 = time.time()
    result = await run_visionllm_pipeline(request_id=request_id, doc_type=doc_type, pages=pages)
    logger.info("VISION PIPELINE  total_time=%dms", int((time.time() - t0) * 1000))
    return result
