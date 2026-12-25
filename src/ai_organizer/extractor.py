"""Smart context extraction for documents and archives without crashing."""

import zipfile
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader

BINARY_EXTENSIONS = {
    ".stp",
    ".step",
    ".x_t",
    ".prt",
    ".igs",
    ".iges",
    ".catpart",
    ".catproduct",
    ".sldprt",
    ".sldasm",
    ".exe",
    ".msi",
    ".dll",
    ".zip",
    ".rar",
    ".7z",
}

UNINFORMATIVE_PATTERNS = {
    "scan",
    "document",
    "безымянный",
    "img",
    "image",
    "picture",
    "screenshot",
    "screen",
    "file",
}


def is_uninformative_name(filename: str) -> bool:
    """Check if a filename is uninformative (digits, codes, scan_, document, etc.)."""
    # If it's mostly digits or matches uninformative patterns
    stem = Path(filename).stem.lower()
    if stem.isdigit():
        return True
    if any(p in stem for p in UNINFORMATIVE_PATTERNS):
        return True
    return False


def extract_context(file_path: Path, max_chars: int = 600) -> str:
    """Safely extract up to max_chars of textual context from supported file types."""
    if not file_path.exists() or not file_path.is_file():
        return ""

    ext = file_path.suffix.lower()

    # Guard against binary/CAD formats
    if ext in BINARY_EXTENSIONS and ext != ".zip":
        return f"[Binary/CAD file: {file_path.name}]"

    text = ""
    try:
        if ext == ".pdf":
            reader = PdfReader(str(file_path))
            pages_text = []
            for page in reader.pages[:3]:  # First 3 pages
                t = page.extract_text()
                if t:
                    pages_text.append(t)
            text = "\n".join(pages_text)

        elif ext == ".docx":
            doc = Document(str(file_path))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            text = "\n".join(paragraphs)

        elif ext == ".xlsx":
            wb = load_workbook(str(file_path), read_only=True, data_only=True)
            sheets = wb.sheetnames
            lines = [f"Sheets: {', '.join(sheets)}"]
            for sheet_name in sheets:
                ws = wb[sheet_name]
                count = 0
                for row in ws.iter_rows(values_only=True):
                    if any(row):
                        non_empty = [str(cell) for cell in row if cell is not None]
                        if non_empty:
                            lines.append(" | ".join(non_empty))
                            count += 1
                            if count >= 5:
                                break
                if len(lines) > 10:
                    break
            text = "\n".join(lines)

        elif ext == ".pptx":
            prs = Presentation(str(file_path))
            titles = []
            for slide in prs.slides[:3]:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for paragraph in shape.text_frame.paragraphs:
                            if paragraph.text.strip():
                                titles.append(paragraph.text.strip())
            text = "\n".join(titles)

        elif ext == ".zip":
            with zipfile.ZipFile(file_path, "r") as zf:
                namelist = zf.namelist()
                text = f"ZIP contents ({len(namelist)} items): " + ", ".join(namelist[:20])

    except Exception as e:
        text = f"[Error reading file content: {e}]"

    if len(text) > max_chars:
        text = text[:max_chars] + "..."

    return text.strip()
