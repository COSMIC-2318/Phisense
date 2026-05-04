import logging

import pytesseract
from PIL import Image

from path_b.utils.image_preprocess import preprocess_image
from path_b.utils.url_utils import URL_PATTERN, deduplicate_urls

logger = logging.getLogger(__name__)

MIN_LINE_LENGTH = 4


def _filter_ocr_noise(text: str) -> str:
    lines = text.splitlines()
    return "\n".join(line for line in lines if len(line.strip()) >= MIN_LINE_LENGTH)


def extract_from_image(image: Image.Image) -> dict[str, list[str] | str]:
    errors: list[str] = []
    all_urls: list[str] = []
    try:
        cleaned = preprocess_image(image)
        raw_text: str = pytesseract.image_to_string(cleaned)
        filtered_text = _filter_ocr_noise(raw_text)
        all_urls.extend(URL_PATTERN.findall(filtered_text))
    except Exception as e:
        logger.error("Image extraction failed: %s", e)
        errors.append(f"image: {e}")
    return {
        "all_urls": deduplicate_urls(all_urls),
        "source": "image",
        "errors": errors,
    }


def extract_from_image_file(file_path: str) -> dict[str, list[str] | str]:
    try:
        image = Image.open(file_path)
    except Exception as e:
        logger.error("Failed to open image %s: %s", file_path, e)
        return {"all_urls": [], "source": "image", "errors": [f"image: {e}"]}
    return extract_from_image(image)
