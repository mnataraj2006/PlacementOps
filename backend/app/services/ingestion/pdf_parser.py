"""Secure PDF text extraction using PyMuPDF."""

from dataclasses import dataclass

import pymupdf

MAX_PDF_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_EXTRACTED_CHARS = 100_000


@dataclass(frozen=True)
class PDFExtractionResult:
    """Extracted text and metadata from a validated PDF document."""

    text: str
    page_count: int


def extract_text_from_pdf_bytes(
    filename: str | None,
    pdf_bytes: bytes,
) -> PDFExtractionResult:
    """Validate PDF file type/size/magic header and extract page-annotated text."""
    if not filename or not filename.lower().endswith(".pdf"):
        raise ValueError("Only .pdf files are accepted.")

    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty.")

    if len(pdf_bytes) > MAX_PDF_SIZE_BYTES:
        raise ValueError(
            f"PDF exceeds maximum allowed size of {MAX_PDF_SIZE_BYTES // (1024 * 1024)} MB."
        )

    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise ValueError("Invalid PDF file signature.")

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError("Unable to parse PDF document.") from exc

    try:
        page_count = len(doc)
        if page_count == 0:
            raise ValueError("PDF contains zero pages.")

        pages_text: list[str] = []
        for idx, page in enumerate(doc, start=1):
            page_text = page.get_text("text").strip()
            if page_text:
                pages_text.append(f"[PAGE {idx}]\n{page_text}")

        combined = "\n\n".join(pages_text).strip()
        if not combined:
            raise ValueError("PDF contains no extractable text.")

        if len(combined) > MAX_EXTRACTED_CHARS:
            combined = combined[:MAX_EXTRACTED_CHARS]

        return PDFExtractionResult(text=combined, page_count=page_count)
    finally:
        doc.close()
