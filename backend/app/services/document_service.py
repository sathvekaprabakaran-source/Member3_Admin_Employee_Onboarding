import io
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.core.security import compute_sha256, safe_resolve_storage_path, sanitize_filename

DOCUMENT_CATEGORIES = [
    "Resume",
    "Government ID",
    "Educational Certificate",
    "Experience Certificate",
    "Address Proof",
    "Bank Details",
    "Offer Letter",
    "Other HR Document",
]

REQUIRED_DOCUMENT_CATEGORIES = [
    "Government ID",
    "Educational Certificate",
    "Address Proof",
    "Bank Details",
    "Offer Letter",
]

DOCUMENT_STATUSES = [
    "Uploaded",
    "Processing",
    "Pending Review",
    "Verified by HR",
    "Rejected",
    "Re-upload Required",
]

EXTENSION_TO_MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
}


def validate_magic_bytes(ext: str, content: bytes) -> bool:
    """Verify file signature matches declared extension to block disguised executables."""
    if not content:
        return False
    if ext == "pdf":
        return content.startswith(b"%PDF")
    if ext == "docx":
        # DOCX is a ZIP container
        return content.startswith(b"PK\x03\x04") or content.startswith(b"PK\x05\x06")
    if ext in ("jpg", "jpeg"):
        return content.startswith(b"\xff\xd8\xff")
    if ext == "png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    return False


def extract_document_info(ext: str, content: bytes) -> Tuple[str, Dict[str, Any], List[str]]:
    """
    Extract text and basic metadata using PyMuPDF (PDF) or python-docx (DOCX).
    IMPORTANT: Extraction is strictly informational; it NEVER verifies authenticity
    of government IDs or certificates.
    """
    warnings: List[str] = []
    metadata: Dict[str, Any] = {
        "extension": ext,
        "size_bytes": len(content),
        "auto_authenticity_verified": False,
        "verification_note": "Human HR/Officer review is mandatory for document authenticity.",
    }
    text = ""

    if len(content) == 0:
        warnings.append("Empty file uploaded (0 bytes).")
        return text, metadata, warnings

    if ext == "pdf":
        try:
            import fitz  # PyMuPDF

            doc = fitz.open(stream=content, filetype="pdf")
            metadata["page_count"] = doc.page_count
            if doc.metadata:
                metadata["pdf_title"] = doc.metadata.get("title") or None
                metadata["pdf_author"] = doc.metadata.get("author") or None
            pages_text = []
            for page in doc:
                pages_text.append(page.get_text("text"))
            doc.close()
            text = "\n".join(pages_text).strip()
            if not text:
                warnings.append("No selectable text extracted (possibly scanned image or blank PDF). Manual review required.")
            elif len(text) < 25:
                warnings.append("Very little text extracted from PDF. Please check readability.")
        except Exception as exc:
            warnings.append(f"Unreadable or corrupted PDF document: {type(exc).__name__}")
            metadata["unreadable"] = True

    elif ext == "docx":
        try:
            import docx

            document = docx.Document(io.BytesIO(content))
            paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
            table_texts = []
            for table in document.tables:
                for row in table.rows:
                    row_vals = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_vals:
                        table_texts.append(" | ".join(row_vals))
            text = "\n".join(paragraphs + table_texts).strip()
            metadata["paragraph_count"] = len(paragraphs)
            metadata["table_count"] = len(document.tables)
            if not text:
                warnings.append("Empty DOCX document (no readable text content detected).")
        except Exception as exc:
            warnings.append(f"Unreadable or corrupted DOCX document: {type(exc).__name__}")
            metadata["unreadable"] = True

    elif ext in ("jpg", "jpeg", "png"):
        metadata["content_kind"] = "image"
        warnings.append("Image document uploaded. Automated text extraction is not applied; manual visual verification required.")
        if len(content) < 512:
            warnings.append("Image file is very small and may be unreadable.")

    # Missing information heuristic (informational only)
    if text:
        metadata["character_count"] = len(text)
        metadata["word_count"] = len(text.split())
        emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
        dates = re.findall(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", text)
        if emails:
            metadata["detected_emails"] = list(dict.fromkeys(emails))[:5]
        if dates:
            metadata["detected_dates"] = list(dict.fromkeys(dates))[:5]
        if not dates:
            warnings.append("No date value detected in extracted text (verify issue/expiry dates manually).")

    return text[:10000], metadata, warnings


async def process_and_store_upload(file: UploadFile) -> Dict[str, Any]:
    """Validate, hash, extract text, and securely persist an uploaded file."""
    raw_name = file.filename or ""
    if ".." in raw_name or "/" in raw_name.replace("\\", "/") and not raw_name:
        pass
    clean_original = sanitize_filename(raw_name)
    if "." not in clean_original:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must have a valid extension.",
        )

    ext = clean_original.rsplit(".", 1)[-1].lower()
    if ext not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '.{ext}'. Allowed: {', '.join(settings.allowed_extensions_list)}",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes).",
        )
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    if not validate_magic_bytes(ext, content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File content does not match the declared '.{ext}' format.",
        )

    sha256_hash = compute_sha256(content)
    stored_filename = f"{uuid.uuid4().hex}.{ext}"
    docs_dir = settings.storage_path / "documents"
    target_path = safe_resolve_storage_path(docs_dir, stored_filename)
    target_path.write_bytes(content)

    extracted_text, extracted_metadata, warnings = extract_document_info(ext, content)

    return {
        "original_filename": clean_original,
        "stored_filename": stored_filename,
        "file_extension": ext,
        "mime_type": EXTENSION_TO_MIME.get(ext, file.content_type or "application/octet-stream"),
        "file_size_bytes": len(content),
        "sha256_hash": sha256_hash,
        "extracted_text": extracted_text,
        "extracted_metadata": extracted_metadata,
        "extraction_warnings": warnings,
    }


def get_document_file_path(stored_filename: str) -> Path:
    docs_dir = settings.storage_path / "documents"
    path = safe_resolve_storage_path(docs_dir, stored_filename)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found on disk")
    return path
