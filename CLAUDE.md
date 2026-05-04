# PhishSense — Path B: Attachment Extraction Module

## Project Context
Final year B.Tech project. Path B is part of Stage 3 of a 
multimodal phishing detection pipeline. Its only job is to 
extract URLs from PDF, DOCX, and image attachments.

## Output Contract
Every extractor must return:
{
  "all_urls": list[str],   # deduplicated, normalized URLs
  "source": str,           # "pdf" | "docx" | "image"
  "errors": list[str]      # non-fatal errors encountered
}

## Tech Stack
- Python 3.10+
- pdfplumber (text + .hyperlinks)
- PyMuPDF / fitz (image extraction from PDFs)
- python-docx (DOCX text + relationships)
- Pillow + OpenCV (image preprocessing)
- pytesseract (OCR)
- re (URL regex)

## Rules
- No ML models in this module — pure extraction only
- All functions must have type hints
- Each extractor in its own file
- Errors must not crash the pipeline — catch and log
- URL normalization: lowercase, strip trailing slash

## File Structure
path_b/
  __init__.py
  dispatcher.py
  extractors/
    pdf_extractor.py
    docx_extractor.py
    image_extractor.py
  utils/
    url_utils.py
    image_preprocess.py
  tests/
    test_pdf.py
    test_docx.py
    test_image.py