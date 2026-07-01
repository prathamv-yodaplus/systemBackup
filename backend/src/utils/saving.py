import cv2
import numpy as np
from pathlib import Path

from src.constants import DATA_PATH
from src import logger


# ── path helpers ─────────────────────────────────────────────────────────────

def original_path(request_id: str, ext: str = ".png") -> Path:
    return DATA_PATH / request_id / f"document{ext}"

def full_steps_dir(request_id: str) -> Path:
    return DATA_PATH / request_id / "steps"

def crop_dir(request_id: str, idx: int) -> Path:
    return DATA_PATH / request_id / "crops" / f"crop_{idx:03d}"

def crop_steps_dir(request_id: str, idx: int) -> Path:
    return crop_dir(request_id, idx) / "steps"

def crop_preprocessed_path(request_id: str, idx: int) -> Path:
    return crop_dir(request_id, idx) / "preprocessed.png"

def detection_vis_path(request_id: str) -> Path:
    return DATA_PATH / request_id / "steps" / "detection.png"


# ── write helpers ─────────────────────────────────────────────────────────────

def save_image(path: Path, image: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), image)
    logger.debug("SAVED  %s", path)
    return path

def save_crop(request_id: str, idx: int, image: np.ndarray) -> Path:
    path = crop_dir(request_id, idx) / "original.png"
    return save_image(path, image)
