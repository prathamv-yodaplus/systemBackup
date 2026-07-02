import cv2
import numpy as np
import time
import os
from dataclasses import dataclass
from typing import Union


# RESULT
@dataclass
class PreprocessResult:
    image:          np.ndarray   # final processed image — ready for OCR
    steps_applied:  list         # steps that ran, in order
    steps_skipped:  list         # steps that were disabled
    input_shape:    tuple = ()   # original image shape
    output_shape:   tuple = ()   # final image shape
    saved_path:     str   = ""   # path where final image was saved (if any)
    total_ms:       int   = 0    # total processing time in milliseconds



# FUNCTION 1 — GRAYSCALE


def to_grayscale(img: np.ndarray) -> np.ndarray:
    if img is None:
        raise ValueError("img is None — check your file path")

    if len(img.shape) == 2:
        return img  # already grayscale

    channels = img.shape[2]

    if channels == 1 or img.ndim == 2:
        return img

    if channels == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    if channels == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)

    raise ValueError(f"Unexpected channel count: {channels}. Expected 1, 3, or 4.")



# FUNCTION 2 — ENHANCE CONTRAST


def enhance_contrast(
    gray: np.ndarray,
    clip_limit: float = 2.0,
    tile_size: tuple = (8, 8)
) -> np.ndarray:
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_size)
    return clahe.apply(gray)



# PRE-DETECTION PREPROCESSING — runs on full image before YOLO


def preprocess_before_detection(
    source: Union[str, np.ndarray],
    save_dir: str,
    save_output: bool = False,
    output_path: str = "",
) -> PreprocessResult:
    t_start = time.time()

    if isinstance(source, str):
        raw_buf = open(source, "rb").read()
        img = cv2.imdecode(np.frombuffer(raw_buf, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise FileNotFoundError(f"Cannot open: '{source}'")
    elif isinstance(source, np.ndarray):
        img = source.copy()
    else:
        raise TypeError(f"source must be str or ndarray, got {type(source)}")

    input_shape = img.shape
    os.makedirs(save_dir, exist_ok=True)
    cv2.imwrite(f"{save_dir}/s0_input.png", img)

    saved_path = ""
    if save_output and output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        cv2.imwrite(output_path, img)
        saved_path = output_path

    return PreprocessResult(
        image=img, steps_applied=[], steps_skipped=[],
        input_shape=input_shape, output_shape=img.shape,
        saved_path=saved_path, total_ms=int((time.time() - t_start) * 1000),
    )


# POST-CROP PREPROCESSING — runs on each cropped image after YOLO


def preprocess_after_crop(
    source: Union[str, np.ndarray],
    save_dir: str,
    save_output: bool = False,
    output_path: str = "",
) -> PreprocessResult:
    t_start       = time.time()
    steps_applied = []
    steps_skipped = []

    # Load
    if isinstance(source, np.ndarray):
        img = source.copy()
    elif isinstance(source, str):
        raw = np.frombuffer(open(source, "rb").read(), np.uint8)
        img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
        if img is None:
            raise FileNotFoundError(f"Cannot open: '{source}'")
    else:
        raise TypeError(f"source must be str or ndarray, got {type(source)}")

    input_shape = img.shape
    os.makedirs(save_dir, exist_ok=True)
    cv2.imwrite(f"{save_dir}/s0_input.png", img)

    # STEP 1 — GRAYSCALE
    img = to_grayscale(img)
    steps_applied.append("grayscale")
    cv2.imwrite(f"{save_dir}/s1_grayscale.png", img)

    # STEP 2 — ENHANCE CONTRAST (CLAHE)
    img = enhance_contrast(img, clip_limit=2.0)
    steps_applied.append("clahe")
    cv2.imwrite(f"{save_dir}/s2_clahe.png", img)

    saved_path = ""
    if save_output and output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        cv2.imwrite(output_path, img)
        saved_path = output_path

    return PreprocessResult(
        image=img, steps_applied=steps_applied, steps_skipped=steps_skipped,
        input_shape=input_shape, output_shape=img.shape,
        saved_path=saved_path, total_ms=int((time.time() - t_start) * 1000),
    )
