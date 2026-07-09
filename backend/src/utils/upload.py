import fitz  # PyMuPDF
import asyncio
import logging

from pathlib import Path
from fastapi import UploadFile


logger = logging.getLogger(__name__)

async def _read_upload(file: UploadFile) -> list[tuple[bytes, str]]:
    """Read the uploaded file's bytes once. Returns one (bytes, filename) pair per
    page — every page of a PDF is rendered to its own PNG, in order, so every
    pipeline downstream (YOLO crop, OCR, vision LLM) always gets raster image
    bytes, never a PDF. Any other image format comes back as a single-element
    list, so callers always deal with "a list of pages", never a special case."""
    file_bytes = await file.read()
    filename = file.filename or "document.jpg"
    if Path(filename).suffix.lower() != ".pdf":
        return [(file_bytes, filename)]

    page_images = await asyncio.to_thread(convert_pdf_to_image_bytes, file_bytes)
    logger.info("PDF upload converted to image  filename=%s  pages=%d", filename, len(page_images))
    return [(img_bytes, f"document_page{i}.png") for i, img_bytes in enumerate(page_images)]

def convert_pdf_to_image_bytes(file_bytes: bytes) -> list[bytes]:
    """Render every page of a PDF to PNG bytes, in reading order."""
    pdf = fitz.open(stream=file_bytes, filetype="pdf")
    try:
        return [pdf[i].get_pixmap(dpi=300).tobytes("png") for i in range(len(pdf))]
    finally:
        pdf.close()
