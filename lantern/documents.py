"""Read/write support for .txt, .md, .docx, and .pdf documents.

Every function here takes an already-sandboxed absolute Path (callers must
route through `sandbox.resolve_path` first) and never raises on ordinary
failure conditions (missing file, corrupt document, unsupported format) --
it returns a dict with an "error" key instead, so a single bad file can
never crash the agent loop.
"""

from __future__ import annotations

from pathlib import Path

SUPPORTED_EXTENSIONS = {".txt", ".md", ".docx", ".pdf"}


def read_text(path: Path) -> dict:
    """Extract plain text from a supported document. Returns
    {"text": str} on success or {"error": str} on failure.
    """
    path = Path(path)
    if not path.exists():
        return {"error": f"File not found: {path.name}"}
    if path.is_dir():
        return {"error": f"'{path.name}' is a directory, not a document"}

    ext = path.suffix.lower()
    try:
        if ext in (".txt", ".md"):
            return {"text": path.read_text(encoding="utf-8", errors="replace")}
        if ext == ".docx":
            return {"text": _read_docx(path)}
        if ext == ".pdf":
            return {"text": _read_pdf(path)}
        return {"error": f"Unsupported file format: '{ext}'"}
    except Exception as exc:  # noqa: BLE001 - deliberately broad, converted to a safe result
        return {"error": f"Could not read '{path.name}': {exc}"}


def write_text(path: Path, content: str, fmt: str | None = None) -> dict:
    """Write `content` to `path`. Format is inferred from the extension
    unless `fmt` is given explicitly (one of txt/md/docx/pdf).
    Returns {"written": str(path)} on success or {"error": str} on failure.
    """
    path = Path(path)
    ext = (fmt or path.suffix.lstrip(".")).lower()
    if not ext:
        return {"error": "No output format specified or inferable from the path."}
    ext = f".{ext}" if not ext.startswith(".") else ext
    if ext not in SUPPORTED_EXTENSIONS:
        return {"error": f"Unsupported output format: '{ext}'. Use txt, md, docx, or pdf."}

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if ext in (".txt", ".md"):
            path.write_text(content, encoding="utf-8")
        elif ext == ".docx":
            _write_docx(path, content)
        elif ext == ".pdf":
            _write_pdf(path, content)
        return {"written": str(path)}
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Could not write '{path.name}': {exc}"}


def _read_docx(path: Path) -> str:
    from docx import Document

    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append("\t".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def _write_docx(path: Path, content: str) -> None:
    from docx import Document

    doc = Document()
    for line in content.split("\n"):
        doc.add_paragraph(line)
    doc.save(str(path))


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _write_pdf(path: Path, content: str) -> None:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in content.split("\n"):
        if line.strip() == "":
            pdf.ln(6)
            continue
        pdf.multi_cell(pdf.epw, 6, text=line)
    pdf.output(str(path))
