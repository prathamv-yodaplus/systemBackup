import cv2
import numpy as np
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from src import logger



# ENUMS & DATACLASSES
class Severity(Enum):
    ERROR   = "error"    # reject — cannot OCR
    WARNING = "warning"  # proceed with caution


@dataclass
class QualityIssue:
    """One failed check."""
    check:     str        # check name e.g. "sharpness"
    severity:  Severity
    message:   str        # human-readable explanation
    value:     float      # measured value
    threshold: float      # threshold it failed against


@dataclass
class QualityResult:
    """
    Full result from QualityGate.check().

    passed = True  even if there are WARNINGs — only ERRORs cause failure.
    action = "proceed"           → all checks passed, send to OCR
           = "warn_and_proceed"  → warnings only, proceed but log them
           = "reject"            → one or more ERRORs, do not OCR
    """
    passed:  bool
    issues:  list          # list[QualityIssue]
    scores:  dict          # raw measured values for all checks
    action:  str           # "proceed" | "warn_and_proceed" | "reject"

    @property
    def errors(self):
        return [i for i in self.issues if i.severity == Severity.ERROR]

    @property
    def warnings(self):
        return [i for i in self.issues if i.severity == Severity.WARNING]

    def summary(self) -> str:
        """Human-readable summary — print this when logging rejections."""
        lines = [
            f"Quality Gate: {'PASS ✅' if self.passed else 'FAIL ❌'} "
            f"| Action: {self.action.upper()}"
        ]
        for issue in self.errors:
            lines.append(f"  ❌ ERROR   [{issue.check}] {issue.message}")
        for issue in self.warnings:
            lines.append(f"  ⚠️  WARNING [{issue.check}] {issue.message}")
        if not self.issues:
            lines.append("  ✅ All 5 checks passed")
        lines.append("  ── scores ")
        lines.append(f"  resolution   : {self.scores['width']}x{self.scores['height']} px")
        lines.append(f"  sharpness    : {self.scores['sharpness']:.1f}")
        lines.append(f"  brightness   : {self.scores['brightness']:.1f}")
        lines.append(f"  contrast     : {self.scores['contrast']:.1f}")
        lines.append(f"  text_density : {self.scores['text_density']:.4f}")
        return "\n".join(lines)



# QUALITY GATE


class QualityGate:
    """
    Runs 5 checks on a grayscale image and returns a QualityResult.

    Default thresholds are calibrated for:
      - Passport / ID card / document scans
      - Phone camera photos of documents
      - Scanned PDFs rendered as images

    Adjust thresholds in __init__ if your documents are systematically
    triggering false rejections (e.g. very dark historical documents).
    """

    def __init__(
        self,
        min_width:        int   = 200,
        min_height:       int   = 150,
        min_sharpness:    float = 10.0,
        min_brightness:   float = 20.0,
        max_brightness:   float = 252.0,
        min_contrast:     float = 5.0,
        min_text_density: float = 0.001,
        max_text_density: float = 0.95,
    ):
        self.min_width        = min_width
        self.min_height       = min_height
        self.min_sharpness    = min_sharpness
        self.min_brightness   = min_brightness
        self.max_brightness   = max_brightness
        self.min_contrast     = min_contrast
        self.min_text_density = min_text_density
        self.max_text_density = max_text_density

    # CHECK 1: RESOLUTION
    def _check_resolution(self, gray: np.ndarray) -> list:
        """
        Image must be large enough for OCR engines to read text.
        Tesseract and PaddleOCR both need ~300 DPI equivalent.
        For an ID card, that means at least 400x300 pixels.
        """
        issues = []
        h, w   = gray.shape[:2]

        if w < self.min_width:
            issues.append(QualityIssue(
                check     = "resolution",
                severity  = Severity.ERROR,
                message   = f"Width {w}px is below minimum {self.min_width}px — re-upload at higher resolution",
                value     = float(w),
                threshold = float(self.min_width)
            ))
        if h < self.min_height:
            issues.append(QualityIssue(
                check     = "resolution",
                severity  = Severity.ERROR,
                message   = f"Height {h}px is below minimum {self.min_height}px — re-upload at higher resolution",
                value     = float(h),
                threshold = float(self.min_height)
            ))
        return issues

    # ── CHECK 2: SHARPNESS 
    def _check_sharpness(self, gray: np.ndarray) -> list:
        """
        Laplacian variance measures edge sharpness.
        How it works:
          - Laplacian operator detects rapid intensity changes (edges)
          - Sharp image → strong edges → high variance
          - Blurry image → soft edges → low variance
        A blurry image means OCR will misread or skip characters entirely.
        """
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        if lap_var < self.min_sharpness:
            return [QualityIssue(
                check     = "sharpness",
                severity  = Severity.ERROR,
                message   = (
                    f"Image too blurry (score={lap_var:.1f}, min={self.min_sharpness}) "
                    f"— hold camera steady or use scanner"
                ),
                value     = lap_var,
                threshold = self.min_sharpness
            )]
        return []

    # ── CHECK 3: BRIGHTNESS ────────────
    def _check_brightness(self, gray: np.ndarray) -> list:
        """
        Mean pixel value across the entire image.
        Too dark  (< 30) → text is invisible, OCR reads nothing
        Too bright (> 252) → overexposed, text details washed out (warning)

        Note: white paper documents naturally have mean brightness 230–252.
        max_brightness is set to 252 (not 245) to avoid false warnings
        on normal white-background documents.
        """
        brightness = float(gray.mean())

        if brightness < self.min_brightness:
            return [QualityIssue(
                check     = "brightness",
                severity  = Severity.ERROR,
                message   = (
                    f"Image too dark (mean={brightness:.1f}, min={self.min_brightness}) "
                    f"— improve lighting or increase exposure"
                ),
                value     = brightness,
                threshold = self.min_brightness
            )]
        if brightness > self.max_brightness:
            return [QualityIssue(
                check     = "brightness",
                severity  = Severity.WARNING,
                message   = (
                    f"Image overexposed (mean={brightness:.1f}, max={self.max_brightness}) "
                    f"— text details may be washed out"
                ),
                value     = brightness,
                threshold = self.max_brightness
            )]
        return []

    # ── CHECK 4: CONTRAST ─
    def _check_contrast(self, gray: np.ndarray) -> list:
        """
        Standard deviation of pixel values.
        Low std dev = pixels are all similar = text and background look alike.
        This catches:
          - Dark image where everything is near-black
          - Washed-out image where everything is near-white
          - Foggy / misted scan
        """
        contrast = float(gray.std())

        if contrast < self.min_contrast:
            return [QualityIssue(
                check     = "contrast",
                severity  = Severity.ERROR,
                message   = (
                    f"Low contrast (std={contrast:.1f}, min={self.min_contrast}) "
                    f"— text is not distinguishable from background"
                ),
                value     = contrast,
                threshold = self.min_contrast
            )]
        return []

    # ── CHECK 5: TEXT DENSITY ──────────
    def _check_text_density(self, gray: np.ndarray) -> list:
        """
        Fraction of pixels classified as 'dark' (text) after Otsu binarization.

        Too low  (< 0.002) → blank page, no content to read
        Too high (> 0.80)  → mostly black, possibly inverted/all-dark image

        Uses Otsu's method to find the best global threshold automatically —
        more reliable than a fixed threshold for varying paper colors.
        """
        _, binary    = cv2.threshold(
            gray, 0, 255,
            cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
        )
        text_density = float((binary > 0).mean())

        if text_density < self.min_text_density:
            return [QualityIssue(
                check     = "text_density",
                severity  = Severity.ERROR,
                message   = (
                    f"Page appears blank (density={text_density:.4f}, "
                    f"min={self.min_text_density}) — no text detected"
                ),
                value     = text_density,
                threshold = self.min_text_density
            )]
        if text_density > self.max_text_density:
            return [QualityIssue(
                check     = "text_density",
                severity  = Severity.WARNING,
                message   = (
                    f"Very high dark pixel density (density={text_density:.3f}) "
                    f"— image may be inverted or mostly black"
                ),
                value     = text_density,
                threshold = self.max_text_density
            )]
        return []

    # ── MAIN CHECK ────────
    def check(self, gray: np.ndarray) -> QualityResult:
        """
        Run all 5 checks and return a QualityResult.

        Args:
            gray: grayscale image (H, W), dtype uint8
                  Must already be grayscale — run to_grayscale() first.

        Returns:
            QualityResult with .passed, .issues, .scores, .action

        Example:
            result = gate.check(gray)
            if not result.passed:
                print(result.summary())
                return {"status": "rejected", "reasons": [i.message for i in result.errors]}
        """
        if gray is None:
            raise ValueError("gray is None")
        if len(gray.shape) != 2:
            raise ValueError(
                f"Expected grayscale (2D) image, got shape {gray.shape}. "
                f"Run to_grayscale() first."
            )

        h, w = gray.shape

        # Run all 5 checks and collect issues
        issues = []
        issues += self._check_resolution(gray)
        issues += self._check_sharpness(gray)
        issues += self._check_brightness(gray)
        issues += self._check_contrast(gray)
        issues += self._check_text_density(gray)

        # Compute scores for logging
        _, binary    = cv2.threshold(
            gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
        )
        scores = {
            "width":        w,
            "height":       h,
            "sharpness":    float(cv2.Laplacian(gray, cv2.CV_64F).var()),
            "brightness":   float(gray.mean()),
            "contrast":     float(gray.std()),
            "text_density": float((binary > 0).mean()),
        }

        # Determine overall result
        errors   = [i for i in issues if i.severity == Severity.ERROR]
        warnings = [i for i in issues if i.severity == Severity.WARNING]

        if errors:
            action = "reject"
            passed = False
        elif warnings:
            action = "warn_and_proceed"
            passed = True
        else:
            action = "proceed"
            passed = True

        return QualityResult(
            passed = passed,
            issues = issues,
            scores = scores,
            action = action,
        )



# HELPER — drop-in function for pipeline use


def run_quality_gate(
    gray: np.ndarray,
    gate: Optional[QualityGate] = None,
    raise_on_fail: bool = False,
    verbose: bool = True
) -> QualityResult:
    """
    Convenience wrapper around QualityGate.check().

    Args:
        gray          : grayscale image (H, W)
        gate          : QualityGate instance. None = use default thresholds.
        raise_on_fail : if True, raises ValueError on rejection
        verbose       : if True, prints summary for failures and warnings

    Returns:
        QualityResult

    Raises:
        ValueError: if raise_on_fail=True and image is rejected

    Example — in your LangGraph node or preprocessing pipeline:
        result = run_quality_gate(gray)
        if not result.passed:
            return {"status": "rejected", "issues": [i.message for i in result.errors]}
        # continue to OCR
    """
    if gate is None:
        gate = QualityGate()

    result = gate.check(gray)

    logger.debug("QUALITY  passed=%s  action=%s  scores=%s", result.passed, result.action, result.scores)
    if not result.passed:
        logger.warning("QUALITY FAIL  errors=%s", [e.message for e in result.errors])
    elif result.warnings:
        logger.debug("QUALITY WARN  warnings=%s", [w.message for w in result.warnings])

    if verbose and (not result.passed or result.warnings):
        print(result.summary())

    if raise_on_fail and not result.passed:
        reasons = " | ".join(i.message for i in result.errors)
        raise ValueError(f"Quality gate rejected image: {reasons}")

    return result



# ENTRY POINT


# if __name__ == "__main__":
#     from pathlib import Path

#     PROJECT_ROOT = Path(__file__).parent.parent.parent
#     DATA_PATH    = PROJECT_ROOT / "data"

#     image_path = (
#         DATA_PATH
#         / "6c841b73-a175-4937-94d8-82063de46bbe"
#         / "5020399573152657634_PASSPORT_FRONT.JPG"
#     )

#     # Load and convert to grayscale
#     img  = cv2.imread(str(image_path))
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

#     # Run quality gate
#     result = run_quality_gate(gray, verbose=True)

#     print(f"\nAction : {result.action}")
#     print(f"Passed : {result.passed}")

#     if result.passed:
#         print("→ Image is good — proceed to OCR")
#     else:
#         print("→ Image rejected — ask user to re-upload")
#         for issue in result.errors:
#             print(f"  Reason: {issue.message}")