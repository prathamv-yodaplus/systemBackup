import cv2
import numpy as np
from pathlib import Path

from src.constants import DATA_PATH
from src import logger


# ── path helpers ─────────────────────────────────────────────────────────────
# Every pipeline variant (v3, v6, ...) gets its own subtree under data/{request_id}/{pipeline}/
# so runs from different pipelines on the same upload never clobber each other's crops/steps.

def original_path(request_id: str, page: int = 0, ext: str = ".png") -> Path:
    return DATA_PATH / request_id / f"page_{page:02d}" / f"document{ext}"

def pipeline_dir(request_id: str, pipeline: str) -> Path:
    return DATA_PATH / request_id / pipeline

def pipeline_page_dir(request_id: str, pipeline: str, page: int = 0) -> Path:
    """A PDF upload contributes one page_N subfolder per page under a pipeline's
    tree; a plain image upload just gets the single page_00 folder. Reading
    helpers (list_pipeline_images/tables/matrices) walk the pipeline root
    recursively, so they pick up every page automatically without changes."""
    return pipeline_dir(request_id, pipeline) / f"page_{page:02d}"

def full_steps_dir(request_id: str, pipeline: str, page: int = 0) -> Path:
    return pipeline_page_dir(request_id, pipeline, page) / "steps"

def crop_dir(request_id: str, pipeline: str, idx: int, page: int = 0) -> Path:
    return pipeline_page_dir(request_id, pipeline, page) / "crops" / f"crop_{idx:03d}"

def crop_steps_dir(request_id: str, pipeline: str, idx: int, page: int = 0) -> Path:
    return crop_dir(request_id, pipeline, idx, page) / "steps"

def crop_preprocessed_path(request_id: str, pipeline: str, idx: int, page: int = 0) -> Path:
    return crop_dir(request_id, pipeline, idx, page) / "preprocessed.png"

def detection_vis_path(request_id: str, pipeline: str, page: int = 0) -> Path:
    return pipeline_page_dir(request_id, pipeline, page) / "steps" / "detection.png"

def ocr_result_dir(request_id: str, pipeline: str, idx: int, page: int = 0) -> Path:
    """Where each crop's native PaddleOCR result gets saved — both engines' result
    objects support .save_to_img() (annotated visualization) and .save_to_json()
    (the raw text/bbox/score matrix), so v3 and v6 share this same folder shape."""
    return crop_dir(request_id, pipeline, idx, page) / "ocr_result"

def table_html_path(request_id: str, pipeline: str, idx: int, table_idx: int, page: int = 0) -> Path:
    return crop_dir(request_id, pipeline, idx, page) / "tables" / f"table_{table_idx:02d}.html"


# ── write helpers ─────────────────────────────────────────────────────────────

def save_image(path: Path, image: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), image)
    logger.debug("SAVED  %s", path)
    return path

def save_crop(request_id: str, pipeline: str, idx: int, image: np.ndarray, page: int = 0) -> Path:
    path = crop_dir(request_id, pipeline, idx, page) / "original.png"
    return save_image(path, image)

def save_table_html(path: Path, html: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    logger.debug("SAVED  %s", path)
    return path


# ── read helpers ─────────────────────────────────────────────────────────────

def list_pipeline_images(request_id: str, pipeline: str) -> list[str]:
    """Every step/crop image saved for one pipeline run, as URL paths under /files/
    (see the StaticFiles mount in main.py) — ready to hand straight to a frontend."""
    root = pipeline_dir(request_id, pipeline)
    if not root.exists():
        return []
    images = sorted(root.rglob("*.png")) + sorted(root.rglob("*.jpg"))
    return [f"/files/{p.relative_to(DATA_PATH).as_posix()}" for p in sorted(images)]

def list_pipeline_tables(request_id: str, pipeline: str) -> list[str]:
    """Every table HTML export saved for one pipeline run, as URL paths under /files/."""
    root = pipeline_dir(request_id, pipeline)
    if not root.exists():
        return []
    return [f"/files/{p.relative_to(DATA_PATH).as_posix()}" for p in sorted(root.rglob("*.html"))]

def list_pipeline_matrices(request_id: str, pipeline: str) -> list[str]:
    """Every raw OCR result JSON (text/bbox/score matrix) saved for one pipeline run,
    as URL paths under /files/."""
    root = pipeline_dir(request_id, pipeline)
    if not root.exists():
        return []
    return [f"/files/{p.relative_to(DATA_PATH).as_posix()}" for p in sorted(root.rglob("*.json"))]
