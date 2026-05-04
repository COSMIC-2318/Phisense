# PhishSense — Path B: Attachment URL Extraction

Path B is Stage 3 of the PhishSense multimodal phishing detection pipeline. It extracts URLs from email attachments (PDF, DOCX, and images) and returns a clean, deduplicated, normalized list. It does **not** classify or score URLs — that is handled by downstream stages.

## Installation

**Python 3.10+** required.

```bash
pip install pdfplumber PyMuPDF python-docx Pillow opencv-python-headless pytesseract numpy pytest
```

Tesseract OCR is also required for image extraction:

```bash
# macOS
brew install tesseract

# Ubuntu/Debian
sudo apt install tesseract-ocr

# conda
conda install -c conda-forge tesseract
```

## Usage

```python
from path_b.dispatcher import dispatch

result = dispatch("/path/to/attachment.pdf")

print(result["all_urls"])   # ["https://example.com/login", ...]
print(result["source"])     # "pdf" | "docx" | "image"
print(result["errors"])     # [] if clean, or list of non-fatal error strings
```

Supported file types: `.pdf`, `.docx`, `.png`, `.jpg`, `.jpeg`, `.bmp`, `.tiff`, `.tif`, `.gif`, `.webp`

## Output Format

Every extractor returns the same dictionary:

```python
{
    "all_urls": list[str],  # deduplicated, normalized URLs
    "source":   str,        # "pdf" | "docx" | "image"
    "errors":   list[str]   # non-fatal errors (empty if clean)
}
```

URLs are normalized: lowercased, trailing slashes stripped, bare `www.` URLs prefixed with `http://`.

## Project Structure

```
path_b/
  dispatcher.py              # Entry point — detects file type, routes to extractor
  extractors/
    pdf_extractor.py         # pdfplumber (text + hyperlinks) + PyMuPDF (embedded images)
    docx_extractor.py        # python-docx paragraphs + relationship table
    image_extractor.py       # Pillow + pytesseract OCR
  utils/
    url_utils.py             # URL regex, normalization, deduplication
    image_preprocess.py      # Grayscale, upscale, Otsu threshold, deskew

tests/                       # 90 tests across all modules
```

## How Extraction Works

**PDF** — Two layers: (1) visible text + hyperlink annotations via pdfplumber; (2) embedded images passed through OCR via PyMuPDF.

**DOCX** — Two layers: (1) paragraph text via python-docx; (2) relationship table for hidden hyperlink targets behind "Click Here" text.

**Images** — Preprocessing (grayscale → upscale → Otsu threshold → deskew) then Tesseract OCR, followed by URL regex on cleaned text.

## Running Tests

```bash
TESSDATA_PREFIX=/path/to/tessdata python -m pytest tests/ -v
```

Image tests are automatically skipped if Tesseract is not installed. Total: **90 tests**.

## Pipeline Context

```
Email → Stage 1-2 (parsing, headers) → Stage 3 / Path B (URL extraction) → Stage 4+ (scoring, classification)
```

Path B never raises exceptions — all errors are caught and returned in the `errors` field.
