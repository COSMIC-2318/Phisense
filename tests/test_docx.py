from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree
import pytest

from path_b.extractors.docx_extractor import (
    _extract_hyperlink_rels,
    _extract_paragraph_urls,
    extract_from_docx,
)

WMAIN = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WREL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _add_hyperlink(doc: Document, url: str, display_text: str) -> None:
    rel_id = doc.part.relate_to(url, RT.HYPERLINK, is_external=True)
    p = doc.add_paragraph()
    hyperlink = etree.SubElement(p._element, f"{{{WMAIN}}}hyperlink")
    hyperlink.set(f"{{{WREL}}}id", rel_id)
    run = etree.SubElement(hyperlink, f"{{{WMAIN}}}r")
    text_el = etree.SubElement(run, f"{{{WMAIN}}}t")
    text_el.text = display_text


@pytest.fixture()
def docx_with_text_urls(tmp_path: object) -> str:
    path = str(tmp_path / "text_urls.docx")  # type: ignore[operator]
    doc = Document()
    doc.add_paragraph("Visit https://example.com/phish for details")
    doc.add_paragraph("Also http://malware.test/payload here")
    doc.save(path)
    return path


@pytest.fixture()
def docx_with_hyperlinks(tmp_path: object) -> str:
    path = str(tmp_path / "hyperlinks.docx")  # type: ignore[operator]
    doc = Document()
    doc.add_paragraph("Click the links below:")
    _add_hyperlink(doc, "https://hidden-link.example.org/track", "Link 1")
    _add_hyperlink(doc, "https://another-hidden.example.org", "Link 2")
    doc.save(path)
    return path


@pytest.fixture()
def docx_with_both(tmp_path: object) -> str:
    path = str(tmp_path / "both.docx")  # type: ignore[operator]
    doc = Document()
    doc.add_paragraph("See https://example.com/in-text for info")
    _add_hyperlink(doc, "https://hidden.example.org/rel", "Hidden")
    doc.save(path)
    return path


@pytest.fixture()
def docx_with_duplicates(tmp_path: object) -> str:
    path = str(tmp_path / "dupes.docx")  # type: ignore[operator]
    doc = Document()
    doc.add_paragraph("Link: https://example.com/")
    doc.add_paragraph("Same: https://example.com")
    _add_hyperlink(doc, "https://EXAMPLE.COM/", "Again")
    doc.save(path)
    return path


@pytest.fixture()
def empty_docx(tmp_path: object) -> str:
    path = str(tmp_path / "empty.docx")  # type: ignore[operator]
    doc = Document()
    doc.save(path)
    return path


@pytest.fixture()
def corrupted_file(tmp_path: object) -> str:
    path = str(tmp_path / "corrupted.docx")  # type: ignore[operator]
    with open(path, "wb") as f:
        f.write(b"this is not a valid docx file at all")
    return path


class TestExtractParagraphUrls:
    def test_finds_urls_in_text(self, docx_with_text_urls: str) -> None:
        doc = Document(docx_with_text_urls)
        urls = _extract_paragraph_urls(doc)
        assert "https://example.com/phish" in urls
        assert "http://malware.test/payload" in urls

    def test_empty_doc_returns_empty(self, empty_docx: str) -> None:
        doc = Document(empty_docx)
        assert _extract_paragraph_urls(doc) == []

    def test_hyperlink_only_doc_has_no_text_urls(self, docx_with_hyperlinks: str) -> None:
        doc = Document(docx_with_hyperlinks)
        urls = _extract_paragraph_urls(doc)
        for u in urls:
            assert "hidden" not in u


class TestExtractHyperlinkRels:
    def test_finds_hyperlink_rels(self, docx_with_hyperlinks: str) -> None:
        doc = Document(docx_with_hyperlinks)
        urls = _extract_hyperlink_rels(doc)
        assert "https://hidden-link.example.org/track" in urls
        assert "https://another-hidden.example.org" in urls

    def test_ignores_non_hyperlink_rels(self, docx_with_text_urls: str) -> None:
        doc = Document(docx_with_text_urls)
        urls = _extract_hyperlink_rels(doc)
        assert urls == []

    def test_empty_doc_returns_empty(self, empty_docx: str) -> None:
        doc = Document(empty_docx)
        assert _extract_hyperlink_rels(doc) == []


class TestExtractFromDocx:
    def test_output_contract_keys(self, docx_with_text_urls: str) -> None:
        result = extract_from_docx(docx_with_text_urls)
        assert set(result.keys()) == {"all_urls", "source", "errors"}
        assert result["source"] == "docx"
        assert isinstance(result["all_urls"], list)
        assert isinstance(result["errors"], list)

    def test_merges_text_and_rel_urls(self, docx_with_both: str) -> None:
        result = extract_from_docx(docx_with_both)
        urls = result["all_urls"]
        assert "https://example.com/in-text" in urls
        assert "https://hidden.example.org/rel" in urls
        assert not result["errors"]

    def test_deduplicates_urls(self, docx_with_duplicates: str) -> None:
        result = extract_from_docx(docx_with_duplicates)
        normalized = [u for u in result["all_urls"] if "example.com" in u]
        assert len(normalized) == 1

    def test_corrupted_file_graceful(self, corrupted_file: str) -> None:
        result = extract_from_docx(corrupted_file)
        assert result["all_urls"] == []
        assert result["source"] == "docx"
        assert len(result["errors"]) == 1
        assert "docx" in result["errors"][0]

    def test_nonexistent_file(self) -> None:
        result = extract_from_docx("/nonexistent/path.docx")
        assert result["all_urls"] == []
        assert result["source"] == "docx"
        assert len(result["errors"]) == 1

    def test_empty_docx(self, empty_docx: str) -> None:
        result = extract_from_docx(empty_docx)
        assert result["all_urls"] == []
        assert result["errors"] == []
        assert result["source"] == "docx"

    def test_text_urls_only(self, docx_with_text_urls: str) -> None:
        result = extract_from_docx(docx_with_text_urls)
        assert "https://example.com/phish" in result["all_urls"]
        assert "http://malware.test/payload" in result["all_urls"]

    def test_hyperlink_rels_only(self, docx_with_hyperlinks: str) -> None:
        result = extract_from_docx(docx_with_hyperlinks)
        assert "https://hidden-link.example.org/track" in result["all_urls"]
        assert "https://another-hidden.example.org" in result["all_urls"]
