import asyncio
import logging
from fastapi import UploadFile



logger= logging.getLogger(__name__)



async def run_visionllm_pipeline(
    request_id: str, 
    doc_type: str, 
    file: UploadFile
):
    