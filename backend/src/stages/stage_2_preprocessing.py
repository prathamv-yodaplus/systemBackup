import cv2
import numpy as np
import time
import os
from dataclasses import dataclass
from typing import Optional, Union

import jdeskew.estimator
import jdeskew.utility




# CONFIG
@dataclass
class PreprocessConfig:
    # Step toggles — set False to skip a step
    do_grayscale:        bool  = True
    do_deskew:           bool  = True
    do_denoise:          bool  = True
    do_enhance_contrast: bool  = True
    do_binarize:         bool  = True

    # Deskew
    deskew_max_angle:    float = 10.0

    # Denoise
    denoise_strength:    int   = 10
    denoise_template:    int   = 7
    denoise_search:      int   = 21

    # Contrast (CLAHE)
    clahe_clip_limit:    float = 2.0
    clahe_tile_size:     tuple = (8, 8)

    # Binarize
    binarize_method:     str   = "adaptive"
    binarize_block:      int   = 11
    binarize_C:          int   = 2



# RESULT
@dataclass
class PreprocessResult:
    image:          np.ndarray   # final processed image — ready for OCR
    steps_applied:  list         # steps that ran, in order
    steps_skipped:  list         # steps that were disabled
    skew_angle:     float = 0.0  # detected skew in degrees (0.0 = none)
    scale_applied:  float = 1.0  # upscale factor (1.0 = not upscaled)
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



# FUNCTION 2 — DESKEW


def deskew(gray: np.ndarray) -> tuple[np.ndarray, float]:
    if not isinstance(gray, np.ndarray):
        raise TypeError("Input must be a NumPy ndarray.")

    if len(gray.shape) != 2:
        raise ValueError(
            f"deskew() expects a grayscale (2D) image. "
            f"Got shape {gray.shape}. Run to_grayscale() first."
        )

    try:
        # get_angle() accepts grayscale directly — no BGR conversion needed
        angle = jdeskew.estimator.get_angle(gray)
    except Exception as e:
        print(f"[deskew] Angle estimation failed: {e}. Returning original.")
        return gray, 0.0

    # rotate() preserves grayscale — no back-conversion needed
    corrected = jdeskew.utility.rotate(gray, angle, border_value=255)

    return corrected, angle



# FUNCTION 3 — DENOISE


def denoise(
    gray: np.ndarray,
    strength: int = 10,
    template_size: int = 7,
    search_size: int = 21
) -> np.ndarray:
    return cv2.fastNlMeansDenoising(
        gray,
        h=strength,
        templateWindowSize=template_size,
        searchWindowSize=search_size
    )



# FUNCTION 4 — ENHANCE CONTRAST


def enhance_contrast(
    gray: np.ndarray,
    clip_limit: float = 2.0,
    tile_size: tuple = (8, 8)
) -> np.ndarray:
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_size)
    return clahe.apply(gray)



# FUNCTION 5 — BINARIZE


def binarize(
    gray: np.ndarray,
    method: str = "adaptive",
    block_size: int = 11,
    C: int = 2
) -> np.ndarray:
    if method == "adaptive":
        return cv2.adaptiveThreshold(
            gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            block_size,
            C
        )
    elif method == "otsu":
        _, binary = cv2.threshold(
            gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        return binary
    elif method == "simple":
        _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
        return binary
    else:
        raise ValueError(
            f"method must be 'adaptive', 'otsu', or 'simple'. Got: '{method}'"
        )






# PRESETS


def make_config(preset: str) -> PreprocessConfig:
    presets = {
        "default": PreprocessConfig(),

        "digital_pdf": PreprocessConfig(
            do_deskew=False,
            do_denoise=False,
            clahe_clip_limit=1.5,
        ),

        "fax": PreprocessConfig(
            denoise_strength=15,
            clahe_clip_limit=3.0,
            binarize_block=15,
            binarize_C=4,
        ),

        "phone_photo": PreprocessConfig(
            denoise_strength=12,
            clahe_clip_limit=2.5,
            binarize_block=31,
            binarize_C=3,
        ),

        "paddleocr": PreprocessConfig(
            do_binarize=False,
            do_deskew=False,
            do_denoise=False,
            clahe_clip_limit=2.0,
        ),

        "id_card": PreprocessConfig(
            denoise_strength=7,
            clahe_clip_limit=2.0,
            binarize_method="adaptive",
            binarize_block=11,
            binarize_C=2,
        ),
    }

    if preset not in presets:
        raise ValueError(
            f"Unknown preset '{preset}'. "
            f"Choose from: {list(presets.keys())}"
        )
    return presets[preset]



# FUNCTION 7 — PREPROCESS (COMBINER)


def preprocess(
    source: Union[str, np.ndarray],
    config: Optional[PreprocessConfig] = None,
    save_steps: bool = False,
    save_dir: str = "/tmp/preprocess_steps",
    save_output: bool = False,
    output_path: str = ""
) -> PreprocessResult:
    if config is None:
        config = PreprocessConfig()

    t_start       = time.time()
    steps_applied = []
    steps_skipped = []
    skew_angle    = 0.0
    scale_applied = 1.0
    source_path   = ""

    # Load — use imdecode to bypass the ultralytics cv2.imread monkey-patch
    # which crashes on multi-frame TIFFs with different frame sizes
    if isinstance(source, str):
        source_path = source
        raw = np.frombuffer(open(source, "rb").read(), np.uint8)
        img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
        if img is None:
            # fallback for formats imdecode can't handle (some TIFFs, PDFs)
            try:
                from PIL import Image
                pil = Image.open(source).convert("RGB")
                img = np.array(pil)[:, :, ::-1]  # RGB → BGR
            except Exception:
                raise FileNotFoundError(f"Cannot open image file: '{source}'")

    elif isinstance(source, np.ndarray):
        img = source.copy()

    else:
        raise TypeError(
            f"source must be a file path (str) or numpy array. "
            f"Got: {type(source)}"
        )

    input_shape = img.shape

    if save_steps:
        os.makedirs(save_dir, exist_ok=True)
        cv2.imwrite(f"{save_dir}/s0_input.png", img)

    # STEP 1: GRAYSCALE 
    if config.do_grayscale:
        img = to_grayscale(img)
        steps_applied.append("grayscale")
        if save_steps:
            cv2.imwrite(f"{save_dir}/s1_grayscale.png", img)
    else:
        steps_skipped.append("grayscale")

    # # STEP 2: DESKEW
    # if config.do_deskew:
    #     img, skew_angle = deskew(img)                         # FIX 1
    #     steps_applied.append(f"deskew({skew_angle:.2f}°)")   # FIX 2
    #     if save_steps:
    #         cv2.imwrite(f"{save_dir}/s2_deskewed.png", img)  # FIX 3
    # else:
    #     steps_skipped.append("deskew")

    # STEP 3: DENOISE
    if config.do_denoise:
        img = denoise(
            img,
            strength=config.denoise_strength,
            template_size=config.denoise_template,
            search_size=config.denoise_search
        )
        steps_applied.append(f"denoise(h={config.denoise_strength})")
        if save_steps:
            cv2.imwrite(f"{save_dir}/s3_denoised.png", img)
    else:
        steps_skipped.append("denoise")

    # STEP 4: ENHANCE CONTRAST (CLAHE)
    if config.do_enhance_contrast:
        img = enhance_contrast(
            img,
            clip_limit=config.clahe_clip_limit,
            tile_size=config.clahe_tile_size
        )
        steps_applied.append(f"clahe(clip={config.clahe_clip_limit})")
        if save_steps:
            cv2.imwrite(f"{save_dir}/s4_contrast.png", img)
    else:
        steps_skipped.append("enhance_contrast")

    # STEP 5: BINARIZE ─
    if config.do_binarize:
        img = binarize(
            img,
            method=config.binarize_method,
            block_size=config.binarize_block,
            C=config.binarize_C
        )
        steps_applied.append(f"binarize({config.binarize_method})")
        if save_steps:
            cv2.imwrite(f"{save_dir}/s5_binary.png", img)
    else:
        steps_skipped.append("binarize")


    # SAVE FINAL OUTPUT 
    # FIX 6: this block was completely missing from the original
    saved_path = ""

    if save_output:
        if output_path:
            final_path = output_path
        elif source_path:
            base, _ = os.path.splitext(source_path)
            final_path = base + "_processed.png"
        else:
            os.makedirs(save_dir, exist_ok=True)
            final_path = os.path.join(save_dir, "output.png")

        dest_dir = os.path.dirname(final_path)
        if dest_dir:
            os.makedirs(dest_dir, exist_ok=True)

        success = cv2.imwrite(final_path, img)
        if not success:
            raise IOError(
                f"cv2.imwrite failed — could not save to '{final_path}'. "
                f"Check the path and write permissions."
            )
        saved_path = final_path

    

    return PreprocessResult(
        image         = img,
        steps_applied = steps_applied,
        steps_skipped = steps_skipped,
        skew_angle    = skew_angle,
        scale_applied = scale_applied,
        input_shape   = input_shape,
        output_shape  = img.shape,
        saved_path    = saved_path,
        total_ms      = int((time.time() - t_start) * 1000)
    )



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
        skew_angle=0.0, input_shape=input_shape, output_shape=img.shape,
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


# ENTRY POINT


# if __name__ == "__main__":
#     from pathlib import Path

#     DATA_PATH = Path(__file__).parent.parent.parent /"data"

#     image_path = (
#         DATA_PATH
#         / "6c841b73-a175-4937-94d8-82063de46bbe"
#         / "5020399573152657634_PASSPORT_FRONT.JPG"
#     )
    

#     result = preprocess(
#         source=str(image_path),
#         config=make_config("id_card"),
#         save_steps=True,
#         save_dir=str(image_path.parent / "processed"),
#         save_output=True,
#         output_path=str(
#             image_path.parent / "processed" / "passport_final.png"
#         ),
#     )

#     print(f"Steps applied : {result.steps_applied}")
#     print(f"Steps skipped : {result.steps_skipped}")
#     print(f"Skew detected : {result.skew_angle:.2f}°")
#     print(f"Scale applied : {result.scale_applied}x")
#     print(f"Input shape   : {result.input_shape}")
#     print(f"Output shape  : {result.output_shape}")
#     print(f"Saved to      : {result.saved_path}")
#     print(f"Total time    : {result.total_ms}ms")