"""
ml/document_ai/cv_preprocessing.py — Computer Vision Image Preprocessing (Step 10)

Reusable, configurable OpenCV + Pillow preprocessing pipeline for scanned PDFs
and JPEG/PNG images. Preserves original bytes and records exact transform parameters.

Profiles:
- raw: decode to RGB/BGR only (baseline Experiment B comparison)
- light_normalize: DPI/size normalization + EXIF orientation + grayscale + light denoise
- contrast_deskew: DPI/size normalization + grayscale + CLAHE contrast + Hough/minAreaRect deskew
- binarize_clean: contrast_deskew + adaptive Gaussian thresholding + sharpen
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Literal, Optional

import cv2
import numpy as np
from PIL import Image, ImageOps

CV_PREPROCESSING_VERSION = "15.7.0"
PreprocessProfile = Literal["raw", "light_normalize", "contrast_deskew", "binarize_clean"]

MIN_TARGET_WIDTH = 1400
MAX_TARGET_WIDTH = 1800
MAX_PIXEL_BUDGET = 40_000_000


@dataclass
class PreprocessedImage:
    image: np.ndarray
    profile: PreprocessProfile
    preprocessing_version: str
    original_shape: tuple[int, int]
    processed_shape: tuple[int, int]
    deskew_angle_deg: float
    params: dict


def decode_image_bytes(data: bytes) -> np.ndarray:
    """Safely decode PNG/JPEG bytes with EXIF orientation honored."""
    prior = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_PIXEL_BUDGET
    try:
        with Image.open(io.BytesIO(data)) as pil_img:
            pil_img = ImageOps.exif_transpose(pil_img)
            rgb = pil_img.convert("RGB")
            return np.array(rgb)
    finally:
        Image.MAX_IMAGE_PIXELS = prior


def estimate_skew_angle(gray: np.ndarray) -> float:
    """
    Estimate fine page skew angle within [-15, +15] degrees using connected
    foreground text pixel coordinates. Returns angle in degrees to rotate.
    """
    try:
        # Invert so ink is white; threshold with Otsu
        inv = cv2.bitwise_not(gray)
        _, thresh = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        # Dilate horizontally to join characters into text lines
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 3))
        dilated = cv2.dilate(thresh, kernel, iterations=1)
        coords = np.column_stack(np.where(dilated > 0))
        if len(coords) < 200:
            return 0.0
        # Subsample for speed on large images
        if len(coords) > 25_000:
            step = len(coords) // 25_000
            coords = coords[::step]
        rect = cv2.minAreaRect(coords[:, ::-1].astype(np.float32))
        angle = float(rect[-1])
        if angle < -45.0:
            angle = 90.0 + angle
        elif angle > 45.0:
            angle = angle - 90.0
        if abs(angle) < 0.35 or abs(angle) > 15.0:
            return 0.0
        return round(angle, 2)
    except Exception:
        return 0.0


def rotate_image(img: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate image safely around center with white background padding."""
    if abs(angle_deg) < 0.1:
        return img
    h, w = img.shape[:2]
    center = (w / 2.0, h / 2.0)
    mat = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    cos = abs(mat[0, 0])
    sin = abs(mat[0, 1])
    new_w = int((h * sin) + (w * cos))
    new_h = int((h * cos) + (w * sin))
    mat[0, 2] += (new_w / 2.0) - center[0]
    mat[1, 2] += (new_h / 2.0) - center[1]
    border_val = (255, 255, 255) if img.ndim == 3 else 255
    return cv2.warpAffine(
        img,
        mat,
        (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border_val,
    )


def preprocess_image_array(
    rgb_or_gray: np.ndarray,
    profile: PreprocessProfile = "contrast_deskew",
) -> PreprocessedImage:
    """Apply selected CV preprocessing profile while preserving original array."""
    img = rgb_or_gray.copy()
    orig_h, orig_w = img.shape[:2]
    params: dict = {"profile": profile}
    deskew_deg = 0.0

    if profile == "raw":
        return PreprocessedImage(
            image=img,
            profile=profile,
            preprocessing_version=CV_PREPROCESSING_VERSION,
            original_shape=(orig_w, orig_h),
            processed_shape=(orig_w, orig_h),
            deskew_angle_deg=0.0,
            params={"steps": ["decode_only"]},
        )

    # 1. Upscale low-res images / cap huge scans
    scale = 1.0
    if orig_w < MIN_TARGET_WIDTH:
        scale = min(2.5, MIN_TARGET_WIDTH / max(orig_w, 1))
    elif orig_w > MAX_TARGET_WIDTH:
        scale = MAX_TARGET_WIDTH / float(orig_w)

    if abs(scale - 1.0) > 0.02:
        new_w = int(orig_w * scale)
        new_h = int(orig_h * scale)
        interp = cv2.INTER_CUBIC if scale > 1.0 else cv2.INTER_AREA
        img = cv2.resize(img, (new_w, new_h), interpolation=interp)
        params["resize_scale"] = round(scale, 3)

    # 2. Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY) if img.ndim == 3 else img

    # 3. Edge-preserving denoising keeps thin punctuation (':', '.', '-') sharp vs medianBlur
    denoised = (
        cv2.bilateralFilter(gray, 5, 40, 40)
        if profile == "contrast_deskew"
        else (cv2.medianBlur(gray, 3) if profile == "binarize_clean" else cv2.GaussianBlur(gray, (3, 3), 0))
    )

    if profile == "light_normalize":
        # Convert back to 3-channel RGB for uniform OCR input
        out = cv2.cvtColor(denoised, cv2.COLOR_GRAY2RGB)
        ph, pw = out.shape[:2]
        return PreprocessedImage(
            image=out,
            profile=profile,
            preprocessing_version=CV_PREPROCESSING_VERSION,
            original_shape=(orig_w, orig_h),
            processed_shape=(pw, ph),
            deskew_angle_deg=0.0,
            params={**params, "steps": ["resize", "grayscale", "gaussian_denoise"]},
        )

    # 4. CLAHE contrast enhancement (handles uneven scan lighting)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)

    # 5. Deskewing
    deskew_deg = estimate_skew_angle(enhanced)
    if deskew_deg != 0.0:
        enhanced = rotate_image(enhanced, deskew_deg)

    if profile == "contrast_deskew":
        # Mild unsharp mask to crisp thin invoice fonts
        blurred = cv2.GaussianBlur(enhanced, (0, 0), sigmaX=1.0)
        sharpened = cv2.addWeighted(enhanced, 1.35, blurred, -0.35, 0)
        out = cv2.cvtColor(sharpened, cv2.COLOR_GRAY2RGB)
        ph, pw = out.shape[:2]
        return PreprocessedImage(
            image=out,
            profile=profile,
            preprocessing_version=CV_PREPROCESSING_VERSION,
            original_shape=(orig_w, orig_h),
            processed_shape=(pw, ph),
            deskew_angle_deg=deskew_deg,
            params={**params, "steps": ["resize", "grayscale", "median_denoise", "clahe", "deskew", "sharpen"]},
        )

    # 6. binarize_clean: adaptive Gaussian thresholding
    bin_img = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        15,
    )
    out = cv2.cvtColor(bin_img, cv2.COLOR_GRAY2RGB)
    ph, pw = out.shape[:2]
    return PreprocessedImage(
        image=out,
        profile=profile,
        preprocessing_version=CV_PREPROCESSING_VERSION,
        original_shape=(orig_w, orig_h),
        processed_shape=(pw, ph),
        deskew_angle_deg=deskew_deg,
        params={**params, "steps": ["resize", "grayscale", "median_denoise", "clahe", "deskew", "adaptive_threshold"]},
    )
