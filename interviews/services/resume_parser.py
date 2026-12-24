"""Strict PDF validation and text extraction using pypdf."""

from __future__ import annotations

import io
import logging
import re

from django.conf import settings
from pypdf import PdfReader

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
}


class ResumeValidationError(ValueError):
    """Raised when an uploaded file fails strict PDF validation."""


def validate_pdf_upload(uploaded_file) -> None:
    """Validate extension, size, content type, and PDF magic bytes."""
    if uploaded_file is None:
        raise ResumeValidationError("Please attach a PDF resume file.")

    filename = (getattr(uploaded_file, "name", "") or "").strip()
    if not filename.lower().endswith(".pdf"):
        raise ResumeValidationError("Only PDF files (.pdf) are accepted.")

    max_bytes = getattr(settings, "MAX_RESUME_UPLOAD_BYTES", 5 * 1024 * 1024)
    if uploaded_file.size == 0:
        raise ResumeValidationError("The uploaded PDF file is empty.")
    if uploaded_file.size > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        raise ResumeValidationError(f"Resume file size must be {max_mb} MB or smaller.")

    content_type = (getattr(uploaded_file, "content_type", "") or "").lower().split(";")[0].strip()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise ResumeValidationError("Invalid file MIME type. Please upload a valid PDF document.")

    # Verify PDF magic header (%PDF-)
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    try:
        header = uploaded_file.read(5)
    finally:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(pos)

    if header != b"%PDF-":
        raise ResumeValidationError(
            "File content does not match a valid PDF header. Please export your resume as a real PDF."
        )


def extract_text_from_pdf(uploaded_file, max_chars: int = 12000) -> str:
    """Extract and clean text from a validated PDF upload."""
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    try:
        raw_bytes = uploaded_file.read()
    finally:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(pos)

    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise ResumeValidationError(
                    "Encrypted/password-protected PDFs cannot be parsed. Please upload an unlocked PDF."
                ) from exc

        pages_text: list[str] = []
        for page in reader.pages[:10]:
            try:
                text = page.extract_text() or ""
            except Exception as exc:
                logger.warning("Failed to extract text from a PDF page: %s", exc)
                text = ""
            if text.strip():
                pages_text.append(text)

        combined = "\n".join(pages_text)
        cleaned = re.sub(r"[ \t]+", " ", combined)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        return cleaned[:max_chars]
    except ResumeValidationError:
        raise
    except Exception as exc:
        logger.warning("pypdf failed to read PDF: %s", exc)
        raise ResumeValidationError(
            "Could not parse the PDF file. Please verify it is not corrupted."
        ) from exc
