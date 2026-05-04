import math

import cv2
import numpy as np
from PIL import Image

MIN_DPI_DIMENSION = 300


def _to_grayscale(img: np.ndarray) -> np.ndarray:
    if len(img.shape) == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def _upscale_if_small(img: np.ndarray, min_dim: int = MIN_DPI_DIMENSION) -> np.ndarray:
    h, w = img.shape[:2]
    if h >= min_dim and w >= min_dim:
        return img
    scale = max(min_dim / h, min_dim / w)
    new_w = int(w * scale)
    new_h = int(h * scale)
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_CUBIC)


def _threshold_otsu(img: np.ndarray) -> np.ndarray:
    _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binary


def _deskew(img: np.ndarray) -> np.ndarray:
    moments = cv2.moments(img)
    if abs(moments["mu02"]) < 1e-2:
        return img
    skew = moments["mu11"] / moments["mu02"]
    angle = math.degrees(math.atan(skew))
    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(
        img, rotation_matrix, (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def preprocess_image(image: Image.Image) -> Image.Image:
    img = np.array(image)
    img = _to_grayscale(img)
    img = _upscale_if_small(img)
    img = _threshold_otsu(img)
    img = _deskew(img)
    return Image.fromarray(img)
