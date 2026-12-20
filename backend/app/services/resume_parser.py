"""Resume text extraction. Files are processed in memory only; nothing is written to disk."""
import io

PDF_MAGIC = b"%PDF"
ZIP_MAGIC = b"PK\x03\x04"  # .docx is a zip container


class ResumeError(ValueError):
    """Message is safe to show to the user."""


def validate_upload(filename: str, data: bytes, max_mb: int) -> str:
    if not data:
        raise ResumeError("The file is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise ResumeError(f"The file is larger than {max_mb} MB.")
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        if not data.startswith(PDF_MAGIC):
            raise ResumeError("This file is named .pdf but is not a valid PDF.")
        return "pdf"
    if name.endswith(".docx"):
        if not data.startswith(ZIP_MAGIC):
            raise ResumeError("This file is named .docx but is not a valid Word document.")
        return "docx"
    if name.endswith(".txt"):
        if b"\x00" in data[:4096]:
            raise ResumeError("This file is named .txt but contains binary data.")
        return "txt"
    raise ResumeError("Unsupported file type. Please upload a PDF, DOCX or TXT file.")


def extract_text(kind: str, data: bytes) -> str:
    try:
        if kind == "txt":
            text = data.decode("utf-8", errors="replace")
        elif kind == "pdf":
            import fitz  # PyMuPDF

            with fitz.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise ResumeError("This PDF is password protected.")
                text = "\n".join(page.get_text() for page in doc)
        else:
            import docx

            document = docx.Document(io.BytesIO(data))
            parts = [p.text for p in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    parts.append(" | ".join(c.text.strip() for c in row.cells))
            text = "\n".join(parts)
    except ResumeError:
        raise
    except Exception:  # noqa: BLE001 - normalize third-party parser errors into ResumeError.
        raise ResumeError("The file could not be read. It may be corrupt.") from None
    text = text.strip()
    if len(text.split()) < 20:
        raise ResumeError("Almost no text could be extracted. If this is a scanned image, upload a text-based PDF or DOCX.")
    return text
