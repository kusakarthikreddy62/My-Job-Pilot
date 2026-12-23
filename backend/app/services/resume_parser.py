"""Resume text extraction. Files are processed in memory only; nothing is written to disk."""
import io
import zipfile

PDF_MAGIC = b"%PDF"
ZIP_MAGIC = b"PK\x03\x04"  # .docx is a zip container
MAX_PDF_PAGES = 50
MAX_PDF_PAGE_CONTENT_BYTES = 512 * 1024
MAX_PDF_CONTENT_BYTES = 2 * 1024 * 1024
MAX_DOCX_ENTRIES = 2_000
MAX_DOCX_UNCOMPRESSED_BYTES = 20 * 1024 * 1024
MAX_EXTRACTED_TEXT_CHARS = 200_000


class ResumeError(ValueError):
    """Message is safe to show to the user."""


def _append_bounded(parts: list[str], value: str, current_chars: int) -> int:
    next_chars = current_chars + len(value) + (1 if parts else 0)
    if next_chars > MAX_EXTRACTED_TEXT_CHARS:
        raise ResumeError(
            f"The extracted text exceeds the {MAX_EXTRACTED_TEXT_CHARS}-character text limit. "
            "Please upload a shorter resume."
        )
    parts.append(value)
    return next_chars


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
            import pymupdf

            with pymupdf.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise ResumeError("This PDF is password protected.")
                if doc.page_count > MAX_PDF_PAGES:
                    raise ResumeError(
                        f"This PDF exceeds the {MAX_PDF_PAGES}-page limit. Please upload a shorter resume."
                    )
                parts: list[str] = []
                text_chars = 0
                content_bytes = 0
                for page in doc:
                    for xref in page.get_contents():
                        raw_stream = doc.xref_stream_raw(xref)
                        stream_bytes = len(raw_stream) if raw_stream else 0
                        content_bytes += stream_bytes
                        if (stream_bytes > MAX_PDF_PAGE_CONTENT_BYTES
                                or content_bytes > MAX_PDF_CONTENT_BYTES):
                            raise ResumeError(
                                "This PDF exceeds the content-stream size limit. Please upload a simpler or smaller PDF."
                            )
                    text_chars = _append_bounded(parts, page.get_text(), text_chars)
                text = "\n".join(parts)
        else:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > MAX_DOCX_ENTRIES:
                    raise ResumeError(
                        f"This Word document exceeds the {MAX_DOCX_ENTRIES}-file limit."
                    )
                uncompressed_bytes = sum(entry.file_size for entry in entries)
                if uncompressed_bytes > MAX_DOCX_UNCOMPRESSED_BYTES:
                    limit_mb = MAX_DOCX_UNCOMPRESSED_BYTES // (1024 * 1024)
                    raise ResumeError(
                        f"This Word document exceeds the {limit_mb} MB expanded size limit."
                    )

            import docx

            document = docx.Document(io.BytesIO(data))
            parts: list[str] = []
            text_chars = 0
            for paragraph in document.paragraphs:
                text_chars = _append_bounded(parts, paragraph.text, text_chars)
            for table in document.tables:
                for row in table.rows:
                    text_chars = _append_bounded(
                        parts,
                        " | ".join(cell.text.strip() for cell in row.cells),
                        text_chars,
                    )
            text = "\n".join(parts)
    except ResumeError:
        raise
    except Exception:  # noqa: BLE001 - normalize third-party parser errors into ResumeError.
        raise ResumeError("The file could not be read. It may be corrupt.") from None
    if len(text) > MAX_EXTRACTED_TEXT_CHARS:
        raise ResumeError(
            f"The extracted text exceeds the {MAX_EXTRACTED_TEXT_CHARS}-character text limit. "
            "Please upload a shorter resume."
        )
    text = text.strip()
    if len(text.split()) < 20:
        raise ResumeError("Almost no text could be extracted. If this is a scanned image, upload a text-based PDF or DOCX.")
    return text
