import io
import os
from unittest.mock import patch

import fitz
import numpy as np
import pytest
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree
from PIL import Image, ImageDraw, ImageFont

from path_b.dispatcher import dispatch

WMAIN = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WREL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

TESSDATA_AVAILABLE = os.environ.get("TESSDATA_PREFIX") or os.path.isdir(
    "/opt/anaconda3/share/tessdata"
)

PDF_TEXT_URL = "https://pdf-text.example.com/page"
PDF_HYPERLINK_URL = "https://pdf-hidden.example.org/track"
DOCX_TEXT_URL = "https://docx-text.example.com/info"
DOCX_REL_URL = "https://docx-hidden.example.org/rel"
IMAGE_URL = "https://image-ocr.example.com/login"


# ── fixtures ──


@pytest.fixture()
def sample_pdf(tmp_path: object) -> str:
    path = str(tmp_path / "sample.pdf")  # type: ignore[operator]
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 100), f"Visit {PDF_TEXT_URL} for details", fontsize=12)
    page.insert_link({
        "kind": fitz.LINK_URI,
        "from": fitz.Rect(72, 160, 300, 180),
        "uri": PDF_HYPERLINK_URL,
    })
    doc.save(path)
    doc.close()
    return path


@pytest.fixture()
def sample_docx(tmp_path: object) -> str:
    path = str(tmp_path / "sample.docx")  # type: ignore[operator]
    doc = Document()
    doc.add_paragraph(f"Check {DOCX_TEXT_URL} for more")
    rel_id = doc.part.relate_to(DOCX_REL_URL, RT.HYPERLINK, is_external=True)
    p = doc.add_paragraph()
    hyperlink = etree.SubElement(p._element, f"{{{WMAIN}}}hyperlink")
    hyperlink.set(f"{{{WREL}}}id", rel_id)
    run = etree.SubElement(hyperlink, f"{{{WMAIN}}}r")
    text_el = etree.SubElement(run, f"{{{WMAIN}}}t")
    text_el.text = "Hidden link"
    doc.save(path)
    return path


@pytest.fixture()
def sample_image(tmp_path: object) -> str:
    path = str(tmp_path / "sample.png")  # type: ignore[operator]
    img = Image.new("L", (900, 120), color=255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=30)
    draw.text((20, 40), IMAGE_URL, fill=0, font=font)
    img.save(path)
    return path


@pytest.fixture()
def corrupted_pdf(tmp_path: object) -> str:
    path = str(tmp_path / "bad.pdf")  # type: ignore[operator]
    with open(path, "wb") as f:
        f.write(b"not a real pdf")
    return path


@pytest.fixture()
def unknown_file(tmp_path: object) -> str:
    path = str(tmp_path / "data.xyz")  # type: ignore[operator]
    with open(path, "w") as f:
        f.write("hello")
    return path


# ── unit: routing ──


class TestDispatchRouting:
    def test_routes_pdf(self, sample_pdf: str) -> None:
        result = dispatch(sample_pdf)
        assert result["source"] == "pdf"

    def test_routes_docx(self, sample_docx: str) -> None:
        result = dispatch(sample_docx)
        assert result["source"] == "docx"

    @pytest.mark.skipif(not TESSDATA_AVAILABLE, reason="tesseract not configured")
    def test_routes_png(self, sample_image: str) -> None:
        result = dispatch(sample_image)
        assert result["source"] == "image"

    def test_routes_jpg(self, tmp_path: object) -> None:
        path = str(tmp_path / "photo.jpg")  # type: ignore[operator]
        Image.new("L", (10, 10)).save(path)
        with patch("path_b.extractors.image_extractor.pytesseract") as mock_tess:
            mock_tess.image_to_string.return_value = ""
            result = dispatch(path)
        assert result["source"] == "image"

    def test_unsupported_extension(self, unknown_file: str) -> None:
        result = dispatch(unknown_file)
        assert result["all_urls"] == []
        assert len(result["errors"]) == 1
        assert "Unsupported" in result["errors"][0]

    def test_no_extension(self, tmp_path: object) -> None:
        path = str(tmp_path / "noext")  # type: ignore[operator]
        with open(path, "w") as f:
            f.write("data")
        result = dispatch(path)
        assert "Unsupported" in result["errors"][0]


# ── unit: output contract ──


class TestOutputContract:
    def test_pdf_contract(self, sample_pdf: str) -> None:
        result = dispatch(sample_pdf)
        assert set(result.keys()) == {"all_urls", "source", "errors"}
        assert isinstance(result["all_urls"], list)
        assert isinstance(result["errors"], list)
        assert isinstance(result["source"], str)

    def test_docx_contract(self, sample_docx: str) -> None:
        result = dispatch(sample_docx)
        assert set(result.keys()) == {"all_urls", "source", "errors"}

    def test_corrupted_file_does_not_crash(self, corrupted_pdf: str) -> None:
        result = dispatch(corrupted_pdf)
        assert result["source"] == "pdf"
        assert len(result["errors"]) > 0


# ── unit: content extraction ──


class TestContentExtraction:
    def test_pdf_finds_urls(self, sample_pdf: str) -> None:
        result = dispatch(sample_pdf)
        assert PDF_TEXT_URL in result["all_urls"]
        assert PDF_HYPERLINK_URL in result["all_urls"]

    def test_docx_finds_urls(self, sample_docx: str) -> None:
        result = dispatch(sample_docx)
        assert DOCX_TEXT_URL in result["all_urls"]
        assert DOCX_REL_URL in result["all_urls"]

    @pytest.mark.skipif(not TESSDATA_AVAILABLE, reason="tesseract not configured")
    def test_image_finds_url(self, sample_image: str) -> None:
        result = dispatch(sample_image)
        assert any("image-ocr.example.com" in u for u in result["all_urls"])


# ── integration: all three extractors via dispatcher ──


@pytest.mark.skipif(not TESSDATA_AVAILABLE, reason="tesseract not configured")
class TestIntegrationAllExtractors:
    def test_all_three_extract_and_print(
        self, sample_pdf: str, sample_docx: str, sample_image: str, capsys: pytest.CaptureFixture[str],
    ) -> None:
        results: dict[str, dict] = {}
        for label, path in [("PDF", sample_pdf), ("DOCX", sample_docx), ("IMAGE", sample_image)]:
            result = dispatch(path)
            results[label] = result
            print(f"\n{'=' * 40}")
            print(f" {label}: {os.path.basename(path)}")
            print(f"{'=' * 40}")
            print(f" source : {result['source']}")
            print(f" urls   : {result['all_urls']}")
            print(f" errors : {result['errors']}")

        captured = capsys.readouterr()
        assert "PDF" in captured.out
        assert "DOCX" in captured.out
        assert "IMAGE" in captured.out

        assert results["PDF"]["source"] == "pdf"
        assert results["DOCX"]["source"] == "docx"
        assert results["IMAGE"]["source"] == "image"

        assert any("pdf-text.example.com" in u for u in results["PDF"]["all_urls"])
        assert any("docx-text.example.com" in u for u in results["DOCX"]["all_urls"])
        assert any("image-ocr.example.com" in u for u in results["IMAGE"]["all_urls"])

        for label, result in results.items():
            assert not result["errors"], f"{label} had errors: {result['errors']}"
