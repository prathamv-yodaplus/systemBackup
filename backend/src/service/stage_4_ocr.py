
import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import asyncio
import cv2
import numpy as np
import time
import os
from dataclasses import dataclass
from typing import Optional, Union

from paddleocr import PaddleOCR
from src import logger


@dataclass
class OCRLine:
    """One detected text line."""
    text:       str
    confidence: float     # 0.0 – 1.0
    bbox:       list      # [[x1,y1],[x2,y1],[x2,y2],[x1,y2]]


@dataclass
class OCRResult:
    """
    Returned by run_ocr().

    .full_text   → all lines joined — use this for field extraction
    .lines       → list[OCRLine] — per-line access with confidence + bbox
    .confidence  → average confidence across all lines
    .needs_llm   → True if confidence < threshold — route to Vision LLM
    .latency_ms  → how long OCR took in milliseconds
    """
    full_text:   str
    lines:       list        # list[OCRLine]
    confidence:  float
    needs_llm:   bool
    latency_ms:  int
    engine:      str = "paddleocr_v3"



# FUNCTION 1 — LOAD ENGINE
def load_ocr_engine(
    lang:                     str   = "en",
    use_textline_orientation: bool  = False,
    det_thresh:               float = 0.2,
    det_box_thresh:           float = 0.4,
    rec_score_thresh:         float = 0.3,
    rec_batch_size:           int   = 16,
    cpu_threads:              int   = 4,
) -> PaddleOCR:
    """
    Load PaddleOCR v3 models and return the engine.
    Call this ONCE at startup — model loading takes 2–5 seconds.
    Pass the returned engine to run_ocr() for every image.

    Args:
        lang                    : language code.
                                  "en"    = English
                                  "ch"    = Chinese + English
                                  "latin" = Latin scripts (French, Spanish, etc.)
        use_textline_orientation: rotate upside-down text lines.
                                  Set False if preprocessing handles orientation.
        det_thresh              : detection pixel threshold (default 0.3).
                                  Lower = more sensitive (finds more regions).
                                  Higher = stricter (fewer false positives).
        det_box_thresh          : detection box threshold (default 0.5).
                                  Average pixel score in region must exceed this.
        rec_score_thresh        : minimum confidence to keep a line (default 0.5).
                                  Lines below this are filtered out entirely.
        rec_batch_size          : crops recognized per batch (default 6).
                                  Higher = faster on GPU.

    Returns:
        PaddleOCR engine — pass to run_ocr()

    Example:
        engine = load_ocr_engine()
        result = run_ocr(engine, "passport.jpg")
    """
    logger.info("PaddleOCR loading models  lang=%s  mkldnn=%s  threads=%d  batch=%d",
                lang, False, cpu_threads, rec_batch_size)
    t0 = time.time()

    engine = PaddleOCR(
        lang                        = lang,
        use_textline_orientation    = use_textline_orientation,
        text_det_thresh             = det_thresh,
        text_det_box_thresh         = det_box_thresh,
        text_rec_score_thresh       = rec_score_thresh,
        text_recognition_batch_size = rec_batch_size,
        enable_mkldnn               = False,
        cpu_threads                 = cpu_threads,
    )

    logger.info("PaddleOCR models loaded  time=%dms", int((time.time()-t0)*1000))
    return engine



# FUNCTION 2 — PARSE RESULT  (internal helper)
def _parse_paddle_result(raw: list) -> list:
    """
    Parse PaddleOCR v3 predict() output into list[OCRLine].

    v3 returns: list of dicts, one dict per input image.
    Each dict keys:
        rec_texts  → list[str]    — text per line
        rec_scores → list[float]  — confidence per line
        rec_polys  → list[array]  — polygon [[x1,y1],[x2,y1],[x2,y2],[x1,y2]]

    Lines are sorted top-to-bottom, left-to-right by their y position.
    """
    lines = []

    for page in raw:
        if not isinstance(page, dict):
            continue

        rec_texts  = page.get("rec_texts",  [])
        rec_scores = page.get("rec_scores", [])
        rec_polys  = page.get("rec_polys",  [])

        for i, text in enumerate(rec_texts):
            text = str(text).strip()
            if not text:
                continue

            confidence = float(rec_scores[i]) if i < len(rec_scores) else 0.0

            if i < len(rec_polys):
                poly = rec_polys[i]
                bbox = poly.tolist() if isinstance(poly, np.ndarray) else list(poly)
            else:
                bbox = []

            lines.append(OCRLine(
                text       = text,
                confidence = confidence,
                bbox       = bbox,
            ))

    # Sort by reading order: top-to-bottom, left-to-right
    def _sort_key(line):
        try:
            return (line.bbox[0][1], line.bbox[0][0])
        except (IndexError, TypeError):
            return (0, 0)

    lines.sort(key=_sort_key)
    return lines



# FUNCTION 3 — RUN OCR
async def run_ocr(
    engine:               PaddleOCR,
    source:               Union[str, np.ndarray],
    confidence_threshold: float = 0.75,
    return_word_boxes:    bool  = False,
    save_dir:             Optional[str] = None,
) -> OCRResult:
    """
    Run PaddleOCR on one image and return structured result.

    Args:
        engine               : PaddleOCR engine from load_ocr_engine()
        source               : file path (str)  OR  numpy array (gray or BGR)
                               Accepts preprocessing stage output directly.
        confidence_threshold : if avg confidence < this → needs_llm=True
                               Default 0.75.
        return_word_boxes    : also return word-level bounding boxes.
                               Slower — only use when you need exact word positions.
        save_dir             : if given, saves the native OCR-result visualization
                               image (save_to_img) and the raw text/bbox/score
                               matrix (save_to_json) into this directory.

    Returns:
        OCRResult with:
          .full_text   → complete text, one line per \n
          .lines       → list[OCRLine] with text + confidence + bbox per line
          .confidence  → average confidence (0.0–1.0)
          .needs_llm   → True if confidence low or no text found
          .latency_ms  → processing time in ms

    Examples:
        # From file path
        result = run_ocr(engine, "passport.jpg")

        # From preprocessing numpy array
        pre    = preprocess(source="passport.jpg", ...)
        result = run_ocr(engine, pre.image)

        print(result.full_text)
        print(result.confidence)

        if result.needs_llm:
            # route to Vision LLM fallback
            pass
    """
    t0 = time.time()

    # Prepare input 
    if isinstance(source, str):
        if not os.path.exists(source):
            raise FileNotFoundError(f"Image not found: '{source}'")
        inp = source

    elif isinstance(source, np.ndarray):
        # PaddleOCR predict() accepts numpy arrays
        # Grayscale (2D) → convert to BGR so internal pipeline handles it
        inp = cv2.cvtColor(source, cv2.COLOR_GRAY2BGR) if len(source.shape) == 2 else source

    else:
        raise TypeError(
            f"source must be a file path (str) or numpy array. Got: {type(source)}"
        )

    raw = await asyncio.to_thread(engine.predict, inp, return_word_box=return_word_boxes)

    if save_dir:
        for page in raw:
            try:
                page.save_to_img(save_dir)
                page.save_to_json(save_dir)
            except Exception as e:
                logger.warning("Failed to save OCR result to %s: %s", save_dir, e)

    # Parse
    lines = _parse_paddle_result(raw)

    # Build result ─
    if lines:
        avg_conf  = sum(l.confidence for l in lines) / len(lines)
        full_text = "\n".join(l.text for l in lines)
    else:
        avg_conf  = 0.0
        full_text = ""

    latency = int((time.time()-t0)*1000)
    logger.debug("OCR raw  lines=%d  avg_conf=%.3f  time=%dms", len(lines), avg_conf, latency)
    if not lines:
        logger.warning("OCR returned 0 lines — image may be blank or unreadable")

    return OCRResult(
        full_text  = full_text,
        lines      = lines,
        confidence = avg_conf,
        needs_llm  = avg_conf < confidence_threshold or len(lines) == 0,
        latency_ms = latency,
    )



# FUNCTION 4 — GET LOW CONFIDENCE LINES
def get_low_confidence_lines(
    result:    OCRResult,
    threshold: float = 0.70,
) -> list:
    """
    Return lines where OCR confidence is below threshold.
    Use these for targeted re-extraction instead of re-running
    the whole document through a Vision LLM.

    Args:
        result    : OCRResult from run_ocr()
        threshold : lines below this confidence are returned. Default 0.70.

    Returns:
        list[OCRLine]

    Example:
        low = get_low_confidence_lines(result, threshold=0.70)
        for line in low:
            print(f"[{line.confidence:.3f}] {line.text}")
    """
    return [line for line in result.lines if line.confidence < threshold]



