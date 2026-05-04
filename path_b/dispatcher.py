import logging
import os

from path_b.extractors.docx_extractor import extract_from_docx
from path_b.extractors.image_extractor import extract_from_image_file
from path_b.extractors.pdf_extractor import extract_from_pdf

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".gif", ".webp"}

_DISPATCH = {
    ".pdf": extract_from_pdf,
    ".docx": extract_from_docx,
}


def dispatch(file_path: str) -> dict[str, list[str] | str]:
    ext = os.path.splitext(file_path)[1].lower()

    if ext in _DISPATCH:
        return _DISPATCH[ext](file_path)

    if ext in IMAGE_EXTENSIONS:
        return extract_from_image_file(file_path)

    return {
        "all_urls": [],
        "source": ext.lstrip(".") or "unknown",
        "errors": [f"Unsupported file type: {ext or '(no extension)'}"],
    }
