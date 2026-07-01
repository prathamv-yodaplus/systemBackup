import sys
import time
import threading
import argparse
import concurrent.futures
from pathlib import Path

import yaml
import requests

API_BASE    = "http://localhost:8000"
DATASET_DIR = Path(__file__).parent / "test_data" / "DataSet"
OUTPUT_YAML = Path(__file__).parent.parent / "frontend" / "results.yaml"
WORKERS     = 4

_LOCK      = threading.Lock()
_IMG_EXTS  = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".pdf"}


def _doc_type_from_name(stem: str) -> str:
    s = stem.upper()
    if "_PASSPORT_" in s:
        return "passport"
    if "_DL_" in s or "_DRIVING_" in s:
        return "driving_licence"
    if "_PAN_" in s:
        return "pan"
    return "other"


def _call_api(image_path: Path, api_base: str) -> dict:
    doc_type = _doc_type_from_name(image_path.stem)

    r = requests.post(f"{api_base}/requests", timeout=120)
    r.raise_for_status()
    request_id = r.json()["request_id"]

    with open(image_path, "rb") as fh:
        r = requests.post(
            f"{api_base}/requests/{request_id}/upload",
            data={"doc_type": doc_type},
            files={"file": (image_path.name, fh)},
            timeout=10_000,
        )
    r.raise_for_status()
    data = r.json()

    return {
        "request_id": request_id,
        "doc_type":   data.get("doc_type"),
        "confidence": data.get("confidence"),
        "lines":      data.get("lines_detected"),
        "fields":     data.get("extracted_fields", {}),
    }


def _write_result(stem: str, entry: dict, output_yaml: Path) -> None:
    with _LOCK:
        current: dict = {}
        if output_yaml.exists():
            current = yaml.safe_load(output_yaml.read_text(encoding="utf-8")) or {}
        current[stem] = entry
        output_yaml.write_text(
            yaml.dump(current, default_flow_style=False, allow_unicode=True),
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run DataSet images through the OCR API.")
    parser.add_argument("--workers", type=int, default=WORKERS, help="Concurrent API calls (default 4)")
    parser.add_argument("--api",     default=API_BASE,          help="API base URL")
    parser.add_argument("--output",  default=str(OUTPUT_YAML),  help="Output YAML path")
    parser.add_argument("--resume",  action="store_true",       help="Skip images already in output file")
    args = parser.parse_args()

    api_base    = args.api
    output_yaml = Path(args.output)

    images = sorted(
        p for p in DATASET_DIR.iterdir()
        if p.suffix.lower() in _IMG_EXTS
    )
    if not images:
        print(f"No images found in {DATASET_DIR}")
        sys.exit(1)

    already_done: set[str] = set()
    if args.resume and output_yaml.exists():
        existing = yaml.safe_load(output_yaml.read_text(encoding="utf-8")) or {}
        already_done = {k for k, v in existing.items() if "error" not in v}
        print(f"Resuming — {len(already_done)} already done")

    todo = [img for img in images if img.stem not in already_done]
    print(f"Processing {len(todo)} / {len(images)} images  (workers={args.workers})")
    print(f"Output → {output_yaml}\n")

    done   = 0
    errors = 0
    start  = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(_call_api, img, api_base): img for img in todo}

        for future in concurrent.futures.as_completed(futures):
            img = futures[future]
            elapsed = time.time() - start
            total   = done + errors

            try:
                result = future.result()
                _write_result(img.stem, result, output_yaml)
                done += 1
                rate = done / elapsed * 60 if elapsed > 0 else 0
                print(f"[{total + 1}/{len(todo)}] ✓  {img.name:<55}  conf={result['confidence']:.2f}  {rate:.1f}/min")
            except Exception as exc:
                _write_result(img.stem, {"error": str(exc)}, output_yaml)
                errors += 1
                print(f"[{total + 1}/{len(todo)}] ✗  {img.name:<55}  {exc}")

    elapsed = time.time() - start
    print(f"\nFinished — {done} ok, {errors} errors, {elapsed:.0f}s total")
    print(f"Results saved to {OUTPUT_YAML}")


if __name__ == "__main__":
    main()
