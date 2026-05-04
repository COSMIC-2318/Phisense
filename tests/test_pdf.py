import io
from unittest.mock import patch

import fitz
import numpy as np
import pytest
from PIL import Image

from path_b.extractors.pdf_extractor import (
    _extract_images_and_ocr,
    _extract_text_and_hyperlinks,
    extract_from_pdf,
)


@pytest.fixture()
def pdf_with_links(tmp_path: object) -> str:
    path = str(tmp_path / "links.pdf")  # type: ignore[operator]
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 100), "Visit https://example.com/phish for details", fontsize=12)
    page.insert_text((72, 130), "Also check http://malware.test/payload", fontsize=12)
    link_rect = fitz.Rect(72, 160, 300, 180)
    page.insert_link({
        "kind": fitz.LINK_URI,
        "from": link_rect,
        "uri": "https://hidden-link.example.org/track",
    })
    page.insert_text((72, 175), "Click here for more", fontsize=12)
    doc.save(path)
    doc.close()
    return path


@pytest.fixture()
def pdf_with_image(tmp_path: object) -> str:
    path = str(tmp_path / "image.pdf")  # type: ignore[operator]
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    img_array = np.full((50, 200, 3), 200, dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(img_array).save(buf, format="PNG")
    page.insert_image(fitz.Rect(72, 200, 272, 250), stream=buf.getvalue())
    doc.save(path)
    doc.close()
    return path


@pytest.fixture()
def pdf_with_duplicate_urls(tmp_path: object) -> str:
    path = str(tmp_path / "dupes.pdf")  # type: ignore[operator]
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 100), "Link: https://example.com/", fontsize=12)
    page.insert_text((72, 130), "Same: https://example.com", fontsize=12)
    link_rect = fitz.Rect(72, 160, 300, 180)
    page.insert_link({
        "kind": fitz.LINK_URI,
        "from": link_rect,
        "uri": "https://EXAMPLE.COM/",
    })
    doc.save(path)
    doc.close()
    return path


@pytest.fixture()
def encrypted_pdf(tmp_path: object) -> str:
    path = str(tmp_path / "encrypted.pdf")  # type: ignore[operator]
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "https://secret.example.com")
    doc.save(
        path,
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="user",
        permissions=fitz.PDF_PERM_ACCESSIBILITY,
    )
    doc.close()
    return path


@pytest.fixture()
def empty_pdf(tmp_path: object) -> str:
    path = str(tmp_path / "empty.pdf")  # type: ignore[operator]
    doc = fitz.open()
    doc.new_page()
    doc.save(path)
    doc.close()
    return path


class TestExtractTextAndHyperlinks:
    def test_finds_text_urls(self, pdf_with_links: str) -> None:
        urls, errors = _extract_text_and_hyperlinks(pdf_with_links)
        assert "https://example.com/phish" in urls
        assert "http://malware.test/payload" in urls
        assert not errors

    def test_finds_hyperlink_annotations(self, pdf_with_links: str) -> None:
        urls, _ = _extract_text_and_hyperlinks(pdf_with_links)
        assert "https://hidden-link.example.org/track" in urls

    def test_encrypted_pdf_returns_error(self, encrypted_pdf: str) -> None:
        urls, errors = _extract_text_and_hyperlinks(encrypted_pdf)
        assert urls == []
        assert len(errors) == 1
        assert "pdfplumber" in errors[0]

    def test_empty_pdf(self, empty_pdf: str) -> None:
        urls, errors = _extract_text_and_hyperlinks(empty_pdf)
        assert urls == []
        assert errors == []


class TestExtractImagesAndOcr:
    def test_calls_image_extractor(self, pdf_with_image: str) -> None:
        mock_result = {
            "all_urls": ["https://ocr-found.example.com"],
            "source": "image",
            "errors": [],
        }
        with patch(
            "path_b.extractors.pdf_extractor.extract_from_image",
            return_value=mock_result,
        ) as mock_fn:
            urls, errors = _extract_images_and_ocr(pdf_with_image)
            mock_fn.assert_called_once()
            assert "https://ocr-found.example.com" in urls
            assert not errors

    def test_no_images_in_text_only_pdf(self, pdf_with_links: str) -> None:
        urls, errors = _extract_images_and_ocr(pdf_with_links)
        assert urls == []
        assert errors == []

    def test_encrypted_pdf_returns_error(self, encrypted_pdf: str) -> None:
        urls, errors = _extract_images_and_ocr(encrypted_pdf)
        assert urls == []
        assert len(errors) == 1
        assert "fitz" in errors[0]


class TestExtractFromPdf:
    def test_output_contract_keys(self, pdf_with_links: str) -> None:
        result = extract_from_pdf(pdf_with_links)
        assert set(result.keys()) == {"all_urls", "source", "errors"}
        assert result["source"] == "pdf"
        assert isinstance(result["all_urls"], list)
        assert isinstance(result["errors"], list)

    def test_merges_text_and_hyperlink_urls(self, pdf_with_links: str) -> None:
        result = extract_from_pdf(pdf_with_links)
        urls = result["all_urls"]
        assert "https://example.com/phish" in urls
        assert "http://malware.test/payload" in urls
        assert "https://hidden-link.example.org/track" in urls

    def test_deduplicates_urls(self, pdf_with_duplicate_urls: str) -> None:
        result = extract_from_pdf(pdf_with_duplicate_urls)
        normalized = [u for u in result["all_urls"] if "example.com" in u]
        assert len(normalized) == 1

    def test_merges_image_ocr_urls(self, pdf_with_image: str) -> None:
        mock_result = {
            "all_urls": ["https://from-image.test/path"],
            "source": "image",
            "errors": [],
        }
        with patch(
            "path_b.extractors.pdf_extractor.extract_from_image",
            return_value=mock_result,
        ):
            result = extract_from_pdf(pdf_with_image)
            assert "https://from-image.test/path" in result["all_urls"]

    def test_encrypted_pdf_graceful(self, encrypted_pdf: str) -> None:
        result = extract_from_pdf(encrypted_pdf)
        assert result["all_urls"] == []
        assert result["source"] == "pdf"
        assert len(result["errors"]) > 0

    def test_empty_pdf(self, empty_pdf: str) -> None:
        result = extract_from_pdf(empty_pdf)
        assert result["all_urls"] == []
        assert result["errors"] == []
        assert result["source"] == "pdf"

    def test_nonexistent_file(self) -> None:
        result = extract_from_pdf("/nonexistent/path.pdf")
        assert result["all_urls"] == []
        assert len(result["errors"]) > 0
        assert result["source"] == "pdf"
