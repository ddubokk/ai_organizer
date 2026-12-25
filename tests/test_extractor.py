"""Unit tests for extractor module."""

import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter

from ai_organizer.extractor import extract_context, is_uninformative_name


def test_is_uninformative_name():
    assert is_uninformative_name("12345.pdf") is True
    assert is_uninformative_name("scan_001.pdf") is True
    assert is_uninformative_name("Document.docx") is True
    assert is_uninformative_name("Безымянный.png") is True
    assert is_uninformative_name("A01_Mold_Spec.pdf") is False


def test_extract_context_nonexistent(tmp_path: Path):
    missing = tmp_path / "nonexistent.pdf"
    assert extract_context(missing) == ""


def test_extract_context_binary(tmp_path: Path):
    cad_file = tmp_path / "A01-Mold.stp"
    cad_file.write_bytes(b"some binary cad content")
    ctx = extract_context(cad_file)
    assert "Binary/CAD file" in ctx


def test_extract_context_txt_like_fallback(tmp_path: Path):
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("Hello world testing context extraction", encoding="utf-8")
    # Non-supported text file returns empty or whatever extractor handles
    assert extract_context(txt_file) == ""


def test_extract_context_pdf(tmp_path: Path):
    pdf_path = tmp_path / "test.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with open(pdf_path, "wb") as f:
        writer.write(f)
    ctx = extract_context(pdf_path)
    assert isinstance(ctx, str)


def test_extract_context_docx(tmp_path: Path):
    docx_path = tmp_path / "test.docx"
    doc = Document()
    doc.add_paragraph("Hello docx content")
    doc.save(str(docx_path))
    ctx = extract_context(docx_path)
    assert "Hello docx content" in ctx


def test_extract_context_xlsx(tmp_path: Path):
    xlsx_path = tmp_path / "test.xlsx"
    wb = Workbook()
    ws = wb.active
    if ws is not None:
        ws.title = "Sheet1"
        ws.append(["Col1", "Col2"])
        ws.append(["Val1", "Val2"])
    wb.save(str(xlsx_path))
    ctx = extract_context(xlsx_path)
    assert "Sheet1" in ctx
    assert "Val1" in ctx


def test_extract_context_pptx(tmp_path: Path):
    pptx_path = tmp_path / "test.pptx"
    pptx_path.write_bytes(b"some bytes")
    with patch("ai_organizer.extractor.Presentation") as mock_prs_cls:
        mock_prs = MagicMock()
        mock_slide = MagicMock()
        mock_shape = MagicMock()
        mock_shape.has_text_frame = True
        mock_p = MagicMock()
        mock_p.text = "Presentation Title"
        mock_shape.text_frame.paragraphs = [mock_p]
        mock_slide.shapes = [mock_shape]
        mock_prs.slides = [mock_slide]
        mock_prs_cls.return_value = mock_prs

        ctx = extract_context(pptx_path)
        assert "Presentation Title" in ctx


def test_extract_context_zip(tmp_path: Path):
    zip_path = tmp_path / "test.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("inner.txt", "inner content")
    ctx = extract_context(zip_path)
    assert "ZIP contents" in ctx
    assert "inner.txt" in ctx


def test_extract_context_errors(tmp_path: Path):
    # Corrupted pdf / docx / xlsx / pptx / zip
    corrupted = tmp_path / "corrupted.pdf"
    corrupted.write_bytes(b"not a valid pdf")
    ctx = extract_context(corrupted)
    assert "[Error reading file content:" in ctx
