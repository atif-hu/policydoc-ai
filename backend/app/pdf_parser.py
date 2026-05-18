from pathlib import Path

import fitz


def extract_pages(pdf_path: Path) -> list[dict]:
    """Extract text per page from a PDF using PyMuPDF."""
    pages: list[dict] = []
    with fitz.open(pdf_path) as doc:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            pages.append({"page": i, "content": text})
    return pages
