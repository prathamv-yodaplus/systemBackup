import base64
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import fitz  # PyMuPDF
import requests
from PIL import Image
from pathlib import Path

RESOLUTIONS = {
    "512px": 512,
    "768px": 768,
    "1024px": 1024,
    "2048px": 2048,
    "4096px": 4096,
    "original": None,
}

# Test order: original first, then decreasing resolution — RESOLUTIONS itself stays
# insertion-ordered smallest-to-largest since that's the natural way to read the
# bucket definitions above.
TEST_ORDER = ["original", "4096px", "2048px", "1024px", "768px", "512px"]

DATA_SET    = Path(__file__).resolve().parent.parent.parent / "AIT"
RESULTS_DIR = Path(__file__).resolve().parent.parent.parent / "AIT_results"
API_BASE    = "http://localhost:8000"

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


#compering the specfic image with the given resolution and compressing it if needed
def compress_image(image: str, resolution: int)->str: # compress in terms of resolution 512px, 786px, 1024px, 2,048px, 4,096px, originalpx
    #Decode base64
    image_bytes=base64.b64decode(image)
    img=Image.open(io.BytesIO(image_bytes))

    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    width, height = img.size
    longest_side = max(width, height)
    if longest_side <= resolution:
        return image

    scale = resolution / longest_side
    new_width = int(width * scale)
    new_height = int(height * scale)

    resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    output_buffer =io.BytesIO()
    image_format = img.format if img.format else "JPEG"

    if image_format.upper() == "JPEG":
        resized_img.save(
            output_buffer,
            format="JPEG",
            quality=95,
            optimize=True,
        )
    else:
        resized_img.save(
            output_buffer,
            format=image_format,
            optimize=True,
        )

    compressed_b64= base64.b64encode(output_buffer.getvalue()).decode("utf-8")
    return compressed_b64


def compress_pdf(pdf_bytes: bytes, resolution: int) -> bytes:
    src_pdf = fitz.open(stream=pdf_bytes, filetype="pdf")
    out_pdf = fitz.open()
    try:
        for page in src_pdf:
            png_bytes = page.get_pixmap(dpi=300).tobytes("png")

            png_b64   = base64.b64encode(png_bytes).decode("utf-8")
            png_b64   = compress_image(png_b64, resolution)
            png_bytes = base64.b64decode(png_b64)

            img = Image.open(io.BytesIO(png_bytes))
            out_page = out_pdf.new_page(width=img.width, height=img.height)
            out_page.insert_image(out_page.rect, stream=png_bytes)
        return out_pdf.tobytes()
    finally:
        src_pdf.close()
        out_pdf.close()


def call_pipeline(
    file_bytes: bytes, filename: str, doc_type: str = "other",
    poll_interval: float = 2.0, poll_timeout: float = 600.0,
) -> dict:
    """POST /requests now creates the request AND kicks off the pipeline as a
    background task in one call, returning immediately with status='processing' —
    so latency here is measured across the poll loop (how long until the
    background job actually finishes), not the near-instant initial response."""
    t0 = time.time()
    try:
        create_resp = requests.post(
            f"{API_BASE}/requests",
            data={"doc_type": doc_type},
            files={"file": (filename, file_bytes)},
            timeout=30,
        )
        create_resp.raise_for_status()
        request_id = create_resp.json()["request_id"]
    except requests.RequestException as e:
        return {
            "request_id":      None,
            "status_code":     None,
            "latency_seconds": round(time.time() - t0, 2),
            "error":           str(e),
        }

    while time.time() - t0 < poll_timeout:
        try:
            poll_resp = requests.get(f"{API_BASE}/requests/{request_id}/analyses", timeout=30)
            poll_resp.raise_for_status()
            body = poll_resp.json()
        except requests.RequestException as e:
            return {
                "request_id":      request_id,
                "status_code":     None,
                "latency_seconds": round(time.time() - t0, 2),
                "error":           str(e),
            }

        if body.get("status") != "processing":
            return {
                "request_id":      request_id,
                "status_code":     poll_resp.status_code,
                "latency_seconds": round(time.time() - t0, 2),
                "response":        body,
            }
        time.sleep(poll_interval)

    return {
        "request_id":      request_id,
        "status_code":     None,
        "latency_seconds": round(time.time() - t0, 2),
        "error":           f"timed out after {poll_timeout}s waiting for status != 'processing'",
    }


def check_vision_response(file_name: str, resolution_name: str, result: dict) -> bool:
    """Log whether the vision adapter actually produced content for this call —
    a 200 status alone doesn't mean the LLM returned anything; the vision call
    can fail server-side (connection refused, bad JSON, etc.) while the HTTP
    request that wraps it still comes back 200. Returns True if real data came
    back, so callers can tell "empty on purpose" apart from "empty because the
    adapter never got a response"."""
    if result.get("status_code") != 200:
        print(f"  -> [{file_name} @ {resolution_name}] no LLM check — request itself failed "
              f"(status={result.get('status_code')})")
        return False

    response    = result.get("response") or {}
    vision_llm  = response.get("vision_llm") or {}
    got_fields  = bool(vision_llm.get("fields"))

    if got_fields:
        print(f"  -> [{file_name} @ {resolution_name}] vision adapter responded — "
              f"{len(vision_llm['fields'])} top-level fields")
    else:
        print(f"  -> [{file_name} @ {resolution_name}] WARNING: vision adapter returned "
              f"NO usable data (empty/unparseable response — check server log for "
              f"'Vision LLM call failed' or 'returned no parseable JSON')")
    return got_fields


def _run_one_resolution(file: Path, is_pdf: bool, file_bytes: bytes, image_b64: str | None,
                         resolution_name: str) -> tuple[str, dict]:
    resolution_value = RESOLUTIONS[resolution_name]

    if resolution_value is None:
        # Original resolution — send the untouched source bytes, no re-encode.
        payload_bytes = file_bytes
    elif is_pdf:
        payload_bytes = compress_pdf(file_bytes, resolution_value)
    else:
        compressed_b64 = compress_image(image_b64, resolution_value)
        payload_bytes  = base64.b64decode(compressed_b64)

    print(f"Processing {file.name} at {resolution_name} resolution...")
    result = call_pipeline(payload_bytes, file.name)

    if result.get("status_code") == 200:
        print(f"  -> [{file.name} @ {resolution_name}] ok  latency={result['latency_seconds']}s")
    else:
        print(f"  -> [{file.name} @ {resolution_name}] FAILED  status={result.get('status_code')}  "
              f"latency={result['latency_seconds']}s  error={result.get('error')}")

    check_vision_response(file.name, resolution_name, result)
    return resolution_name, result


def calling_the_pipelines():
    RESULTS_DIR.mkdir(exist_ok=True)

    # loading the dataset
    for file in sorted(DATA_SET.iterdir()):
        if not file.is_file() or file.suffix.lower() not in IMAGE_SUFFIXES | {".pdf"}:
            continue

        is_pdf     = file.suffix.lower() == ".pdf"
        file_bytes = file.read_bytes()
        image_b64  = None if is_pdf else base64.b64encode(file_bytes).decode("utf-8")

        file_results = {}
        with ThreadPoolExecutor(max_workers=len(TEST_ORDER)) as pool:
            futures = [
                pool.submit(_run_one_resolution, file, is_pdf, file_bytes, image_b64, resolution_name)
                for resolution_name in TEST_ORDER
            ]
            for future in as_completed(futures):
                resolution_name, result = future.result()
                file_results[resolution_name] = result

        out_path = RESULTS_DIR / f"{file.stem}.json"
        out_path.write_text(json.dumps(file_results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Saved: {out_path}")


