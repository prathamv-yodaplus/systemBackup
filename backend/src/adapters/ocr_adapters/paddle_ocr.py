import time
from dataclasses import dataclass
from typing import Optional, Union

import cv2
import numpy as np
from paddleocr import PPStructureV3
from paddleocr._utils.langs import (
    LATIN_LANGS, ARABIC_LANGS, CYRILLIC_LANGS, DEVANAGARI_LANGS, ESLAV_LANGS,
)

from src import logger

# Language codes PP-StructureV3's OCR sub-pipeline can recognize, grouped by script
# family the same way paddleocr itself groups them internally (see
# paddleocr._pipelines.pp_structurev3.PPStructureV3._get_ocr_model_names).
_DIRECT_LANGS = frozenset({
    "ch", "en", "korean", "japan", "chinese_cht", "te", "ka", "ta", "th", "el",
})
SUPPORTED_LANGS = frozenset(
    _DIRECT_LANGS | LATIN_LANGS | ARABIC_LANGS | CYRILLIC_LANGS | DEVANAGARI_LANGS | ESLAV_LANGS
)


@dataclass
class OCRRegion:
    """One detected structural region — text block, title, table, figure, formula, seal, etc."""
    label:      str        # e.g. "text", "table", "title", "figure", "formula", "seal"
    content:    str        # recognized text / markdown content for this region
    bbox:       list       # [x1, y1, x2, y2]
    table_html: str = ""   # HTML table markup — only populated when label == "table"


@dataclass
class StructureResult:
    """Returned by run_structure_ocr()."""
    full_text:  str        # concatenated text/markdown across all regions, in reading order
    regions:    list        # list[OCRRegion], in reading order — every detected box
    tables:     list        # list[OCRRegion] where label == "table" (each with .table_html)
    image:      np.ndarray  # orientation/unwarp-corrected page image — save or reuse this
    confidence: float       # average text-line recognition confidence (0.0 if no text found)
    latency_ms: int
    engine:     str = "paddleocr_structure"


def load_structure_engine(
    lang:                          str   = "en",
    use_doc_orientation_classify:  bool  = True,
    use_doc_unwarping:             bool  = False,
    use_textline_orientation:      bool  = True,
    use_table_recognition:         bool  = True,
    use_seal_recognition:          bool  = False,
    use_formula_recognition:       bool  = False,
    use_chart_recognition:         bool  = False,
    use_region_detection:          bool  = True,
    text_det_thresh:               float = 0.3,
    text_det_box_thresh:           float = 0.6,
    text_rec_score_thresh:         float = 0.0,
) -> PPStructureV3:
    """
    Load the PP-StructureV3 pipeline — layout/region detection, table recognition,
    box detection, and OCR combined into one pass.
    Call this ONCE at startup — loading takes longer than plain PaddleOCR since it
    pulls in the layout + table sub-models. Pass the returned engine to run_structure_ocr().

    Args:
        lang                         : language code — "en", "ch", "latin", etc.
                                        Swap this per-document/experiment for multi-language runs.
        use_doc_orientation_classify : auto-correct whole-page rotation (0/90/180/270).
        use_doc_unwarping            : correct camera-warp/perspective distortion.
        use_textline_orientation     : rotate individual upside-down text lines.
        use_table_recognition        : detect + recognize tables, returns structured HTML per table.
        use_seal_recognition         : detect + read stamps/seals.
        use_formula_recognition      : detect + recognize mathematical formulas.
        use_chart_recognition        : detect + describe charts.
        use_region_detection         : coarse page-region detection before layout parsing —
                                        improves accuracy on multi-column / mixed-layout documents.
        text_det_thresh               : detection pixel threshold — lower = more sensitive.
        text_det_box_thresh           : detection box threshold — average pixel score must exceed this.
        text_rec_score_thresh         : minimum recognition confidence to keep a line.

    Returns:
        PPStructureV3 engine — pass to run_structure_ocr()
    """
    if lang not in SUPPORTED_LANGS:
        raise ValueError(
            f"Unsupported lang '{lang}'. See SUPPORTED_LANGS in this module for the full list "
            f"({len(SUPPORTED_LANGS)} codes across Latin/Arabic/Cyrillic/Devanagari + CJK/Korean/etc.)."
        )

    logger.info(
        "PPStructureV3 loading  lang=%s  table=%s  seal=%s  formula=%s  chart=%s  region=%s",
        lang, use_table_recognition, use_seal_recognition,
        use_formula_recognition, use_chart_recognition, use_region_detection,
    )
    t0 = time.time()

    engine = PPStructureV3(
        lang=lang,
        use_doc_orientation_classify=use_doc_orientation_classify,
        use_doc_unwarping=use_doc_unwarping,
        use_textline_orientation=use_textline_orientation,
        use_table_recognition=use_table_recognition,
        use_seal_recognition=use_seal_recognition,
        use_formula_recognition=use_formula_recognition,
        use_chart_recognition=use_chart_recognition,
        use_region_detection=use_region_detection,
        text_det_thresh=text_det_thresh,
        text_det_box_thresh=text_det_box_thresh,
        text_rec_score_thresh=text_rec_score_thresh,
    )

    logger.info("PPStructureV3 loaded  time=%dms", int((time.time() - t0) * 1000))
    return engine


def _parse_structure_page(page: dict) -> tuple[list, str]:
    """Parse one PP-StructureV3 page result into list[OCRRegion] + reading-order text."""
    table_html_by_index = {
        i: table_res.get("pred_html", "")
        for i, table_res in enumerate(page.get("table_res_list", []))
    }

    regions: list[OCRRegion] = []
    table_idx = 0
    for block in page.get("parsing_res_list", []):
        table_html = ""
        if block.label == "table":
            table_html = table_html_by_index.get(table_idx, "")
            table_idx += 1

        regions.append(OCRRegion(
            label=block.label,
            content=(block.content or "").strip(),
            bbox=list(block.bbox),
            table_html=table_html,
        ))

    full_text = "\n".join(r.content for r in regions if r.content)
    return regions, full_text


def run_structure_ocr(
    engine: PPStructureV3,
    source: Union[str, np.ndarray],
    save_vis_dir: Optional[str] = None,
) -> StructureResult:
    """
    Run PP-StructureV3 on one image — layout/area detection, table detection, box
    detection, and OCR text all in a single call.

    Args:
        engine       : PPStructureV3 engine from load_structure_engine()
        source       : file path (str) or numpy array (BGR)
        save_vis_dir : if given, dumps every native visualization PP-StructureV3
                        produces (layout regions, table cells, OCR-overlay, etc.)
                        via save_to_img(), plus the raw result matrix (text/bbox/
                        score data) via save_to_json() — both into this directory.
                        Distinct from .image, which is just the corrected page.

    Returns:
        StructureResult:
          .regions    → every detected block (text/title/table/figure/...) with its bbox
          .tables     → just the table blocks, each with .table_html
          .full_text  → all region content joined in reading order
          .image      → orientation/unwarp-corrected page image (np.ndarray) — save this
          .confidence → average text-line recognition confidence (0.0–1.0)
          .latency_ms → processing time in ms

    Example:
        engine = load_structure_engine(lang="en")
        result = run_structure_ocr(engine, "invoice.jpg")
        for table in result.tables:
            print(table.table_html)
        cv2.imwrite("corrected.png", result.image)
    """
    t0 = time.time()

    # PP-StructureV3's preprocessors assume a 3-channel BGR image and crash on
    # 2D grayscale input (e.g. from the shared grayscale+CLAHE crop preprocessing) —
    # same conversion run_ocr() already does for the plain v3 engine.
    if isinstance(source, np.ndarray) and source.ndim == 2:
        source = cv2.cvtColor(source, cv2.COLOR_GRAY2BGR)

    pages = list(engine.predict(source))

    all_regions: list[OCRRegion] = []
    text_parts:  list[str] = []
    all_scores:  list[float] = []
    output_image: Optional[np.ndarray] = None

    for page in pages:
        regions, page_text = _parse_structure_page(page)
        all_regions.extend(regions)
        if page_text:
            text_parts.append(page_text)

        overall_ocr_res = page.get("overall_ocr_res") or {}
        all_scores.extend(float(s) for s in overall_ocr_res.get("rec_scores", []))

        if output_image is None:
            doc_preprocessor_res = page.get("doc_preprocessor_res") or {}
            output_image = doc_preprocessor_res.get("output_img")

        if save_vis_dir:
            try:
                page.save_to_img(save_vis_dir)
                page.save_to_json(save_vis_dir)
            except Exception as e:
                logger.warning("Failed to save structure result to %s: %s", save_vis_dir, e)

    tables     = [r for r in all_regions if r.label == "table"]
    full_text  = "\n".join(text_parts)
    confidence = sum(all_scores) / len(all_scores) if all_scores else 0.0
    latency    = int((time.time() - t0) * 1000)

    logger.debug("STRUCTURE OCR  regions=%d  tables=%d  time=%dms",
                 len(all_regions), len(tables), latency)
    if not all_regions:
        logger.warning("Structure OCR returned 0 regions — image may be blank or unreadable")

    return StructureResult(
        full_text=full_text,
        regions=all_regions,
        tables=tables,
        image=output_image,
        confidence=confidence,
        latency_ms=latency,
    )
