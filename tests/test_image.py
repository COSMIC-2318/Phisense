import os
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from path_b.extractors.image_extractor import (
    MIN_LINE_LENGTH,
    _filter_ocr_noise,
    extract_from_image,
)

TESSDATA_AVAILABLE = os.environ.get("TESSDATA_PREFIX") or os.path.isdir(
    "/opt/anaconda3/share/tessdata"
)


@pytest.fixture()
def image_with_url() -> Image.Image:
    img = Image.new("L", (900, 120), color=255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=30)
    draw.text((20, 40), "https://phishing-example.com/login", fill=0, font=font)
    return img


@pytest.fixture()
def noisy_image_with_url(image_with_url: Image.Image) -> Image.Image:
    arr = np.array(image_with_url)
    rng = np.random.RandomState(42)
    noise = rng.randint(-40, 40, arr.shape, dtype=np.int16)
    noisy = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(noisy)


@pytest.fixture()
def blank_image() -> Image.Image:
    return Image.new("L", (200, 200), color=255)


@pytest.fixture()
def image_with_multiple_urls() -> Image.Image:
    img = Image.new("L", (900, 250), color=255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=30)
    draw.text((20, 30), "https://first.example.com/path", fill=0, font=font)
    draw.text((20, 120), "http://second.example.org", fill=0, font=font)
    return img


class TestFilterOcrNoise:
    def test_removes_short_lines(self) -> None:
        text = "ab\nhttps://example.com\nxy\nsome longer line"
        result = _filter_ocr_noise(text)
        assert "ab" not in result
        assert "xy" not in result
        assert "https://example.com" in result
        assert "some longer line" in result

    def test_keeps_lines_at_threshold(self) -> None:
        text = "abcd\nab"
        result = _filter_ocr_noise(text)
        lines = result.splitlines()
        assert "abcd" in lines
        assert "ab" not in lines

    def test_strips_whitespace_before_length_check(self) -> None:
        text = "   a   \nhttps://example.com"
        result = _filter_ocr_noise(text)
        lines = [l for l in result.splitlines() if l.strip()]
        assert len(lines) == 1

    def test_empty_string(self) -> None:
        assert _filter_ocr_noise("") == ""

    def test_all_noise(self) -> None:
        text = "a\nbc\n!!\n   "
        result = _filter_ocr_noise(text)
        assert all(len(line.strip()) < MIN_LINE_LENGTH for line in result.splitlines() if line.strip())


class TestExtractFromImageMocked:
    def test_returns_output_contract(self, blank_image: Image.Image) -> None:
        with patch("path_b.extractors.image_extractor.pytesseract") as mock_tess:
            mock_tess.image_to_string.return_value = ""
            result = extract_from_image(blank_image)
        assert set(result.keys()) == {"all_urls", "source", "errors"}
        assert result["source"] == "image"
        assert isinstance(result["all_urls"], list)
        assert isinstance(result["errors"], list)

    def test_extracts_url_from_ocr_text(self, blank_image: Image.Image) -> None:
        ocr_text = "Visit https://example.com/phish\nab\nhttp://another.test/page\n"
        with patch("path_b.extractors.image_extractor.pytesseract") as mock_tess:
            mock_tess.image_to_string.return_value = ocr_text
            result = extract_from_image(blank_image)
        assert "https://example.com/phish" in result["all_urls"]
        assert "http://another.test/page" in result["all_urls"]
        assert not result["errors"]

    def test_noise_lines_filtered(self, blank_image: Image.Image) -> None:
        ocr_text = "|\n~\nhttps://example.com\n..\n"
        with patch("path_b.extractors.image_extractor.pytesseract") as mock_tess:
            mock_tess.image_to_string.return_value = ocr_text
            result = extract_from_image(blank_image)
        assert result["all_urls"] == ["https://example.com"]

    def test_deduplicates(self, blank_image: Image.Image) -> None:
        ocr_text = "https://example.com/\nhttps://example.com\n"
        with patch("path_b.extractors.image_extractor.pytesseract") as mock_tess:
            mock_tess.image_to_string.return_value = ocr_text
            result = extract_from_image(blank_image)
        normalized = [u for u in result["all_urls"] if "example.com" in u]
        assert len(normalized) == 1

    def test_no_urls_returns_empty(self, blank_image: Image.Image) -> None:
        with patch("path_b.extractors.image_extractor.pytesseract") as mock_tess:
            mock_tess.image_to_string.return_value = "no urls here just words\n"
            result = extract_from_image(blank_image)
        assert result["all_urls"] == []
        assert not result["errors"]

    def test_ocr_exception_handled(self, blank_image: Image.Image) -> None:
        with patch("path_b.extractors.image_extractor.preprocess_image", side_effect=RuntimeError("boom")):
            result = extract_from_image(blank_image)
        assert result["all_urls"] == []
        assert len(result["errors"]) == 1
        assert "boom" in result["errors"][0]


@pytest.mark.skipif(not TESSDATA_AVAILABLE, reason="tesseract not configured")
class TestExtractFromImageIntegration:
    def test_real_ocr_finds_url(self, image_with_url: Image.Image) -> None:
        result = extract_from_image(image_with_url)
        assert any("phishing-example.com" in u for u in result["all_urls"])
        assert not result["errors"]

    def test_real_ocr_noisy_image(self, noisy_image_with_url: Image.Image) -> None:
        result = extract_from_image(noisy_image_with_url)
        assert any("phishing-example.com" in u for u in result["all_urls"])

    def test_real_ocr_blank_image(self, blank_image: Image.Image) -> None:
        result = extract_from_image(blank_image)
        assert result["all_urls"] == []
        assert not result["errors"]

    def test_real_ocr_multiple_urls(self, image_with_multiple_urls: Image.Image) -> None:
        result = extract_from_image(image_with_multiple_urls)
        assert any("first.example.com" in u for u in result["all_urls"])
        assert any("second.example.org" in u for u in result["all_urls"])
