import numpy as np
import pytest
from PIL import Image

from path_b.utils.image_preprocess import (
    MIN_DPI_DIMENSION,
    _deskew,
    _threshold_otsu,
    _to_grayscale,
    _upscale_if_small,
    preprocess_image,
)


@pytest.fixture()
def noisy_rgb_image() -> Image.Image:
    rng = np.random.RandomState(42)
    noise = rng.randint(0, 256, (100, 150, 3), dtype=np.uint8)
    base = np.zeros((100, 150, 3), dtype=np.uint8)
    base[20:80, 30:120] = 255
    img = cv2_blend(base, noise)
    return Image.fromarray(img)


def cv2_blend(base: np.ndarray, noise: np.ndarray) -> np.ndarray:
    return np.clip(base.astype(np.int16) + (noise.astype(np.int16) - 128) // 4, 0, 255).astype(np.uint8)


@pytest.fixture()
def small_gray_image() -> np.ndarray:
    img = np.zeros((50, 80), dtype=np.uint8)
    img[10:40, 20:60] = 200
    return img


@pytest.fixture()
def skewed_image() -> np.ndarray:
    img = np.zeros((200, 200), dtype=np.uint8)
    for row in range(60, 140):
        offset = (row - 100) // 5
        img[row, 50 + offset : 150 + offset] = 255
    return img


class TestToGrayscale:
    def test_converts_rgb(self) -> None:
        rgb = np.zeros((10, 10, 3), dtype=np.uint8)
        result = _to_grayscale(rgb)
        assert len(result.shape) == 2

    def test_keeps_grayscale(self) -> None:
        gray = np.zeros((10, 10), dtype=np.uint8)
        result = _to_grayscale(gray)
        assert result is gray


class TestUpscaleIfSmall:
    def test_upscales_small_image(self, small_gray_image: np.ndarray) -> None:
        result = _upscale_if_small(small_gray_image)
        h, w = result.shape[:2]
        assert h >= MIN_DPI_DIMENSION or w >= MIN_DPI_DIMENSION

    def test_no_change_for_large_image(self) -> None:
        large = np.zeros((400, 500), dtype=np.uint8)
        result = _upscale_if_small(large)
        assert result.shape == (400, 500)

    def test_preserves_aspect_ratio(self, small_gray_image: np.ndarray) -> None:
        original_ratio = small_gray_image.shape[1] / small_gray_image.shape[0]
        result = _upscale_if_small(small_gray_image)
        new_ratio = result.shape[1] / result.shape[0]
        assert abs(original_ratio - new_ratio) < 0.05


class TestThresholdOtsu:
    def test_output_is_binary(self) -> None:
        img = np.random.RandomState(0).randint(0, 256, (100, 100), dtype=np.uint8)
        result = _threshold_otsu(img)
        unique = set(np.unique(result))
        assert unique <= {0, 255}

    def test_shape_preserved(self) -> None:
        img = np.zeros((50, 60), dtype=np.uint8)
        result = _threshold_otsu(img)
        assert result.shape == (50, 60)


class TestDeskew:
    def test_does_not_crash_on_blank(self) -> None:
        blank = np.zeros((100, 100), dtype=np.uint8)
        result = _deskew(blank)
        assert result.shape == (100, 100)

    def test_shape_preserved(self, skewed_image: np.ndarray) -> None:
        result = _deskew(skewed_image)
        assert result.shape == skewed_image.shape

    def test_reduces_skew(self, skewed_image: np.ndarray) -> None:
        import cv2
        moments_before = cv2.moments(skewed_image)
        if abs(moments_before["mu02"]) > 1e-2:
            skew_before = abs(moments_before["mu11"] / moments_before["mu02"])
        else:
            skew_before = 0.0

        result = _deskew(skewed_image)
        moments_after = cv2.moments(result)
        if abs(moments_after["mu02"]) > 1e-2:
            skew_after = abs(moments_after["mu11"] / moments_after["mu02"])
        else:
            skew_after = 0.0

        assert skew_after <= skew_before


class TestPreprocessImage:
    def test_returns_pil_image(self, noisy_rgb_image: Image.Image) -> None:
        result = preprocess_image(noisy_rgb_image)
        assert isinstance(result, Image.Image)

    def test_output_is_grayscale(self, noisy_rgb_image: Image.Image) -> None:
        result = preprocess_image(noisy_rgb_image)
        assert result.mode == "L"

    def test_output_is_binary(self, noisy_rgb_image: Image.Image) -> None:
        result = preprocess_image(noisy_rgb_image)
        pixels = set(np.unique(np.array(result)))
        assert pixels <= {0, 255}

    def test_output_meets_min_dimension(self, noisy_rgb_image: Image.Image) -> None:
        result = preprocess_image(noisy_rgb_image)
        w, h = result.size
        assert w >= MIN_DPI_DIMENSION or h >= MIN_DPI_DIMENSION

    def test_full_pipeline_on_clean_image(self) -> None:
        clean = Image.fromarray(np.full((400, 400), 128, dtype=np.uint8))
        result = preprocess_image(clean)
        assert isinstance(result, Image.Image)
        assert result.size == (400, 400)
