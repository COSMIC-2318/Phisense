import logging

from docx import Document

from path_b.utils.url_utils import URL_PATTERN, deduplicate_urls

logger = logging.getLogger(__name__)


def _extract_paragraph_urls(doc: Document) -> list[str]:
    urls: list[str] = []
    for paragraph in doc.paragraphs:
        urls.extend(URL_PATTERN.findall(paragraph.text))
    return urls


def _extract_hyperlink_rels(doc: Document) -> list[str]:
    urls: list[str] = []
    for rel in doc.part.rels.values():
        if "hyperlink" in rel.reltype and rel.is_external:
            target = rel.target_ref
            if target:
                urls.append(target)
    return urls


def extract_from_docx(file_path: str) -> dict[str, list[str] | str]:
    errors: list[str] = []
    text_urls: list[str] = []
    rel_urls: list[str] = []

    try:
        doc = Document(file_path)
        text_urls = _extract_paragraph_urls(doc)
        rel_urls = _extract_hyperlink_rels(doc)
    except Exception as e:
        logger.error("DOCX extraction failed: %s", e)
        errors.append(f"docx: {e}")

    return {
        "all_urls": deduplicate_urls(text_urls + rel_urls),
        "source": "docx",
        "errors": errors,
    }
