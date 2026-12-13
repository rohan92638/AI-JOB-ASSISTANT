"""
Step 1: turn an uploaded resume file (PDF or DOCX) into plain text.

Everything happens in memory. The file is never saved to disk (privacy).
"""
import io
import re

import pdfplumber
from docx import Document

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


class ResumeParseError(ValueError):
    """Raised with a user-friendly message when a resume can't be read."""


def _extension(filename: str) -> str:
    match = re.search(r"(\.[A-Za-z0-9]+)$", filename or "")
    return match.group(1).lower() if match else ""


def validate_upload(filename: str, size_bytes: int, max_mb: int) -> None:
    """Check file type and size before we try to read it."""
    ext = _extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeParseError("Please upload a PDF or DOCX file. (.doc is not supported; save it as .docx.)")
    if size_bytes == 0:
        raise ResumeParseError("The file is empty.")
    if size_bytes > max_mb * 1024 * 1024:
        raise ResumeParseError(f"The file is too large. Maximum size is {max_mb} MB.")


def _column_split(page) -> float | None:
    """
    Find the x-position of the gap between two text columns, or None for a normal page.
    We look for an empty vertical strip in the middle of the page that no word crosses,
    with plenty of words on both sides.
    """
    words = page.extract_words()
    if len(words) < 40:
        return None
    x_start = int(page.bbox[0])
    width = int(page.width)
    covered = [False] * (width + 1)
    for w in words:
        for x in range(max(0, int(w["x0"]) - x_start), min(width, int(w["x1"]) - x_start) + 1):
            covered[x] = True
    # Longest empty run between 25% and 75% of the page width
    best_start, best_len, run_start = None, 0, None
    for x in range(int(width * 0.25), int(width * 0.75) + 1):
        if not covered[x]:
            run_start = x if run_start is None else run_start
            if x - run_start + 1 > best_len:
                best_start, best_len = run_start, x - run_start + 1
        else:
            run_start = None
    if best_start is None or best_len < 10:
        return None
    gap = x_start + best_start + best_len / 2
    left = sum(1 for w in words if w["x1"] <= gap)
    right = len(words) - left
    if min(left, right) < len(words) * 0.2:
        return None
    return gap


def _page_text(page) -> str:
    """Text of one page; if the two-column reading fails, fall back to normal reading."""
    try:
        gap = _column_split(page)
        if gap:
            x0, top, x1, bottom = page.bbox  # some PDFs don't start at (0, 0)
            left = page.crop((x0, top, gap, bottom)).extract_text() or ""
            right = page.crop((gap, top, x1, bottom)).extract_text() or ""
            return left + "\n" + right
    except Exception:
        pass
    return page.extract_text() or ""


def _pdf_to_text(data: bytes) -> str:
    """Read each page. Two-column resumes are read left column first, then right."""
    pages = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            pages.append(_page_text(page))
    return "\n".join(pages)


def _docx_to_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    lines = [p.text for p in doc.paragraphs]
    # Many resumes put skills or dates inside tables, so read those too.
    for table in doc.tables:
        for row in table.rows:
            cells = []
            for cell in row.cells:
                text = cell.text.strip()
                if text and text not in cells:  # merged cells repeat text
                    cells.append(text)
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def clean_text(text: str) -> str:
    """Normalise spaces and remove empty lines, keep line breaks (they mark sections)."""
    text = text.replace(" ", " ").replace("\t", " ")
    text = re.sub(r"[•●▪◦■►✓➢]", " ", text)  # bullet symbols
    lines = [re.sub(r" {2,}", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def extract_text(filename: str, data: bytes) -> str:
    """Return the cleaned text of a PDF/DOCX resume, or raise ResumeParseError."""
    ext = _extension(filename)
    try:
        if ext == ".pdf":
            raw = _pdf_to_text(data)
        elif ext == ".docx":
            raw = _docx_to_text(data)
        else:
            raise ResumeParseError("Please upload a PDF or DOCX file.")
    except ResumeParseError:
        raise
    except Exception as exc:  # corrupted / password-protected files
        raise ResumeParseError(
            "Could not read this file. It may be damaged or password-protected."
        ) from exc

    text = clean_text(raw)
    if len(text) < 50:
        raise ResumeParseError(
            "Almost no text was found. If your resume is a scanned image, "
            "please upload a text-based PDF or a DOCX file."
        )
    return text
