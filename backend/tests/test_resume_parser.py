import pytest

from app.services.resume_parser import ResumeParseError, extract_text, validate_upload
from tests.conftest import FIXTURES


def test_pdf_text_is_extracted():
    text = extract_text("cv.pdf", (FIXTURES / "sample_resume.pdf").read_bytes())
    assert "Rahul Sharma" in text
    assert "FastAPI" in text


def test_docx_text_and_tables_are_extracted():
    text = extract_text("cv.docx", (FIXTURES / "sample_resume.docx").read_bytes())
    assert "Vision Forge" in text
    assert "Tableau" in text  # comes from a table


def test_scanned_pdf_gives_clear_error():
    with pytest.raises(ResumeParseError, match="scanned"):
        extract_text("cv.pdf", (FIXTURES / "scanned_like.pdf").read_bytes())


def test_corrupt_file_gives_clear_error():
    with pytest.raises(ResumeParseError, match="Could not read"):
        extract_text("cv.pdf", b"this is not a pdf at all" * 10)


@pytest.mark.parametrize("name,size,msg", [
    ("cv.txt", 100, "PDF or DOCX"),
    ("cv.doc", 100, "PDF or DOCX"),
    ("cv.pdf", 0, "empty"),
    ("cv.pdf", 6 * 1024 * 1024, "too large"),
])
def test_validation(name, size, msg):
    with pytest.raises(ResumeParseError, match=msg):
        validate_upload(name, size, max_mb=5)


def test_validation_accepts_uppercase_extension():
    validate_upload("MY_CV.PDF", 1000, max_mb=5)


def test_pdf_with_offset_page_box_still_reads():
    # Some PDFs have a page box that doesn't start at (0, 0); reading must not crash
    import io
    pypdf = pytest.importorskip("pypdf")
    PdfReader, PdfWriter = pypdf.PdfReader, pypdf.PdfWriter
    reader = PdfReader(FIXTURES / "two_column_resume.pdf")
    writer = PdfWriter()
    page = reader.pages[0]
    page.mediabox.lower_left = (20, 20)
    writer.add_page(page)
    buf = io.BytesIO()
    writer.write(buf)
    text = extract_text("cv.pdf", buf.getvalue())
    assert "Data Analyst" in text
