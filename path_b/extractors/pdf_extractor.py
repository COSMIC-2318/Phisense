import io
import logging

import fitz
import pdfplumber
from PIL import Image

from path_b.extractors.image_extractor import extract_from_image
from path_b.utils.url_utils import URL_PATTERN, deduplicate_urls

logger = logging.getLogger(__name__)


def _extract_text_and_hyperlinks(file_path: str) -> tuple[list[str], list[str]]:
    urls: list[str] = []
    errors: list[str] = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                urls.extend(URL_PATTERN.findall(text))
                for link in page.hyperlinks or []:
                    uri = link.get("uri")
                    if uri:
                        urls.append(uri)
    except Exception as e:
        logger.error("pdfplumber extraction failed: %s", e)
        errors.append(f"pdfplumber: {e}")
    return urls, errors


def _extract_images_and_ocr(file_path: str) -> tuple[list[str], list[str]]:
    urls: list[str] = []
    errors: list[str] = []
    try:
        doc = fitz.open(file_path)
        try:
            for page in doc:
                for img_info in page.get_images(full=True):
                    xref = img_info[0]
                    try:
                        base_image = doc.extract_image(xref)
                        image_bytes = base_image["image"]
                        pil_image = Image.open(io.BytesIO(image_bytes))
                        result = extract_from_image(pil_image)
                        urls.extend(result["all_urls"])
                        errors.extend(result["errors"])
                    except Exception as e:
                        logger.error("Image xref %d failed: %s", xref, e)
                        errors.append(f"image xref {xref}: {e}")
        finally:
            doc.close()
    except Exception as e:
        logger.error("PyMuPDF extraction failed: %s", e)
        errors.append(f"fitz: {e}")
    return urls, errors


def extract_from_pdf(file_path: str) -> dict[str, list[str] | str]:
    text_urls, text_errors = _extract_text_and_hyperlinks(file_path)
    image_urls, image_errors = _extract_images_and_ocr(file_path)

    all_urls = text_urls + image_urls
    all_errors = text_errors + image_errors

    return {
        "all_urls": deduplicate_urls(all_urls),
        "source": "pdf",
        "errors": all_errors,
    }
