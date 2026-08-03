from lantern.documents import read_text, write_text


SAMPLE = "Editorial note.\nThe coastal chapter needs a revised timeline.\nSecond paragraph here."


def test_roundtrip_txt(tmp_path):
    p = tmp_path / "note.txt"
    result = write_text(p, SAMPLE)
    assert "written" in result
    read_back = read_text(p)
    assert read_back["text"] == SAMPLE


def test_roundtrip_md(tmp_path):
    p = tmp_path / "note.md"
    write_text(p, SAMPLE)
    read_back = read_text(p)
    assert "coastal chapter" in read_back["text"]


def test_roundtrip_docx(tmp_path):
    p = tmp_path / "note.docx"
    result = write_text(p, SAMPLE)
    assert "written" in result
    read_back = read_text(p)
    assert "coastal chapter" in read_back["text"]
    assert "Second paragraph here." in read_back["text"]


def test_roundtrip_pdf(tmp_path):
    p = tmp_path / "note.pdf"
    result = write_text(p, SAMPLE)
    assert "written" in result
    read_back = read_text(p)
    assert "coastal chapter" in read_back["text"]


def test_read_missing_file_returns_error_not_exception(tmp_path):
    result = read_text(tmp_path / "does_not_exist.txt")
    assert "error" in result


def test_write_unsupported_format_returns_error(tmp_path):
    result = write_text(tmp_path / "note.exe", SAMPLE)
    assert "error" in result


def test_write_creates_parent_dirs(tmp_path):
    p = tmp_path / "output" / "nested" / "note.md"
    result = write_text(p, SAMPLE)
    assert "written" in result
    assert p.exists()


def test_read_directory_returns_error_not_exception(tmp_path):
    d = tmp_path / "a_folder"
    d.mkdir()
    result = read_text(d)
    assert "error" in result


def test_read_empty_file_returns_empty_text_not_error(tmp_path):
    p = tmp_path / "empty.txt"
    p.write_text("", encoding="utf-8")
    result = read_text(p)
    assert result == {"text": ""}


def test_write_format_override_takes_precedence_over_extension(tmp_path):
    """A path with no extension should still write successfully as long as
    an explicit fmt is given (read_text still infers purely from the
    extension, so we check the raw file content directly here)."""
    p = tmp_path / "note_no_extension"
    result = write_text(p, SAMPLE, fmt="md")
    assert "written" in result
    assert p.exists()
    assert "coastal chapter" in p.read_text(encoding="utf-8")


def test_write_no_format_and_no_extension_returns_error(tmp_path):
    p = tmp_path / "note_with_no_extension_at_all"
    result = write_text(p, SAMPLE)
    assert "error" in result


def test_read_docx_includes_table_text(tmp_path):
    from docx import Document

    p = tmp_path / "with_table.docx"
    doc = Document()
    doc.add_paragraph("Intro paragraph before the table.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Source"
    table.cell(0, 1).text = "Claim"
    table.cell(1, 0).text = "Hydrologist"
    table.cell(1, 1).text = "Flow decline is contested"
    doc.save(str(p))

    result = read_text(p)
    assert "Intro paragraph before the table." in result["text"]
    assert "Hydrologist" in result["text"]
    assert "Flow decline is contested" in result["text"]


def test_write_text_overwrites_existing_file_content(tmp_path):
    p = tmp_path / "note.md"
    write_text(p, "First version.")
    result = write_text(p, "Second, replacing version.")
    assert "written" in result
    assert read_text(p)["text"] == "Second, replacing version."
