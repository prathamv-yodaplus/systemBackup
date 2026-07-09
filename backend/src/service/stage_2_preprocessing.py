import asyncio
import cv2
import numpy as np
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Union

from src import logger
from src.utils.object_detection import detector
from src.utils.saving import (
    full_steps_dir, save_crop, save_image,
    crop_steps_dir, crop_preprocessed_path, detection_vis_path,
)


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
    save_image(Path(save_dir) / "s0_input.png", img)

    saved_path = ""
    if save_output and output_path:
        save_image(Path(output_path), img)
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
    save_image(Path(save_dir) / "s0_input.png", img)

    # STEP 1 — GRAYSCALE
    img = to_grayscale(img)
    steps_applied.append("grayscale")
    save_image(Path(save_dir) / "s1_grayscale.png", img)

    # STEP 2 — ENHANCE CONTRAST (CLAHE)
    img = enhance_contrast(img, clip_limit=2.0)
    steps_applied.append("clahe")
    save_image(Path(save_dir) / "s2_clahe.png", img)

    saved_path = ""
    if save_output and output_path:
        save_image(Path(output_path), img)
        saved_path = output_path

    return PreprocessResult(
        image=img, steps_applied=steps_applied, steps_skipped=steps_skipped,
        input_shape=input_shape, output_shape=img.shape,
        saved_path=saved_path, total_ms=int((time.time() - t_start) * 1000),
    )


# SHARED DETECT + CROP FRONT-END — used by every OCR pipeline variant (v3, v6, ...)


async def detect_and_crop_document(
    request_id: str,
    image_path: str,
    pipeline: str,
    page: int = 0,
) -> list[PreprocessResult]:
    """
    Common front-end for every OCR pipeline variant: preprocess the full upload,
    run YOLO to isolate the document from background clutter, save each detected
    crop (plus the full image as crop_000) under data/{request_id}/{pipeline}/page_{page}/,
    and preprocess each crop (grayscale + CLAHE) ready for OCR.

    `page` distinguishes a multi-page PDF's pages from one another — each page is
    rendered to its own image upstream and run through this front-end separately,
    landing in its own page_{page} subfolder. A plain (non-PDF) image upload is
    just the page=0 case.

    Every pipeline should call this before running its own OCR/extraction engine
    on the resulting crops — that way all pipelines see the same detected document
    region, and only the OCR/extraction step differs between them.
    """
    pre_full = await asyncio.to_thread(
        preprocess_before_detection,
        source=image_path,
        save_dir=str(full_steps_dir(request_id, pipeline, page)),
    )
    logger.debug("PREPROCESS_FULL[%s]  page=%d  steps=%s  shape=%s→%s  time=%dms",
                 pipeline, page, pre_full.steps_applied, pre_full.input_shape, pre_full.output_shape, pre_full.total_ms)

    detections = await asyncio.to_thread(
        detector.detect, pre_full.image,
        str(detection_vis_path(request_id, pipeline, page)),
    )
    boxes      = detector.filter_detections(detections)
    yolo_crops = detector.crop_objects(pre_full.image, boxes)
    crops      = [pre_full.image] + yolo_crops  # crop_000 is always the full image
    logger.info("DETECT[%s]  page=%d  objects=%d  yolo_crops=%d  total_crops=%d",
                pipeline, page, len(boxes), len(yolo_crops), len(crops))

    for i, crop in enumerate(crops):
        save_crop(request_id, pipeline, i, crop, page)

    async def _preprocess_crop(crop_img: np.ndarray, idx: int):
        return await asyncio.to_thread(
            preprocess_after_crop,
            source=crop_img,
            save_dir=str(crop_steps_dir(request_id, pipeline, idx, page)),
            save_output=True,
            output_path=str(crop_preprocessed_path(request_id, pipeline, idx, page)),
        )

    pre_results = await asyncio.gather(*[_preprocess_crop(c, i) for i, c in enumerate(crops)])
    logger.debug("PREPROCESS[%s]  page=%d  crops=%d", pipeline, page, len(pre_results))
    return pre_results
