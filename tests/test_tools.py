from lantern.tools import (
    delete_file,
    list_directory,
    move_file,
    read_document,
    search_documents,
    write_document,
)


def make_desk(tmp_path):
    root = tmp_path / "desk"
    (root / "drafts").mkdir(parents=True)
    (root / "drafts" / "coastal_notes.md").write_text(
        "The coastal chapter discusses erosion timelines in detail.", encoding="utf-8"
    )
    (root / "drafts" / "other.md").write_text("Unrelated content about budgets.", encoding="utf-8")
    (root / "policies").mkdir()
    (root / "policies" / "rules.md").write_text(
        "Do not quote erosion figures without citation.", encoding="utf-8"
    )
    (root / "output").mkdir()
    return root


# -- list_directory ---------------------------------------------------------

def test_list_directory_lists_files_and_folders(tmp_path):
    root = make_desk(tmp_path)
    result = list_directory(root, ".")
    names = {e["name"] for e in result["entries"]}
    assert {"drafts", "policies", "output"} <= names


def test_list_directory_hides_dot_lantern(tmp_path):
    root = make_desk(tmp_path)
    (root / ".lantern").mkdir()
    result = list_directory(root, ".")
    names = {e["name"] for e in result["entries"]}
    assert ".lantern" not in names


def test_list_directory_missing_path_returns_error(tmp_path):
    root = make_desk(tmp_path)
    result = list_directory(root, "does_not_exist")
    assert "error" in result


def test_list_directory_on_a_file_returns_error(tmp_path):
    root = make_desk(tmp_path)
    result = list_directory(root, "drafts/coastal_notes.md")
    assert "error" in result


def test_list_directory_rejects_sandbox_escape(tmp_path):
    root = make_desk(tmp_path)
    result = list_directory(root, "../")
    assert "error" in result


# -- search_documents ---------------------------------------------------------

def test_search_documents_finds_case_insensitive_match(tmp_path):
    root = make_desk(tmp_path)
    result = search_documents(root, "EROSION")
    paths = {m["path"] for m in result["matches"]}
    assert "drafts/coastal_notes.md" in paths
    assert "drafts/other.md" not in paths


def test_search_documents_excludes_policy_files(tmp_path):
    root = make_desk(tmp_path)
    result = search_documents(root, "erosion")
    paths = {m["path"] for m in result["matches"]}
    assert not any(p.startswith("policies/") for p in paths)


def test_search_documents_returns_snippet(tmp_path):
    root = make_desk(tmp_path)
    result = search_documents(root, "erosion")
    match = next(m for m in result["matches"] if m["path"] == "drafts/coastal_notes.md")
    assert "erosion" in match["snippet"].lower()


def test_search_documents_no_matches_returns_empty_list(tmp_path):
    root = make_desk(tmp_path)
    result = search_documents(root, "nonexistent_keyword_xyz")
    assert result["matches"] == []


# -- read_document ---------------------------------------------------------

def test_read_document_returns_path_and_text(tmp_path):
    root = make_desk(tmp_path)
    result = read_document(root, "drafts/coastal_notes.md")
    assert result["path"] == "drafts/coastal_notes.md"
    assert "erosion" in result["text"]


def test_read_document_missing_file_returns_error(tmp_path):
    root = make_desk(tmp_path)
    result = read_document(root, "drafts/nope.md")
    assert "error" in result


def test_read_document_rejects_sandbox_escape(tmp_path):
    root = make_desk(tmp_path)
    result = read_document(root, "../outside.txt")
    assert "error" in result


# -- write_document ---------------------------------------------------------

def test_write_document_creates_file(tmp_path):
    root = make_desk(tmp_path)
    result = write_document(root, "output/summary.md", "A short summary.")
    assert "written" in result
    assert (root / "output" / "summary.md").exists()


def test_write_document_rejects_sandbox_escape(tmp_path):
    root = make_desk(tmp_path)
    result = write_document(root, "../escape.md", "content")
    assert "error" in result
    assert not (root.parent / "escape.md").exists()


# -- move_file ---------------------------------------------------------

def test_move_file_moves_within_desk(tmp_path):
    root = make_desk(tmp_path)
    result = move_file(root, "drafts/other.md", "output/other_moved.md")
    assert "moved_to" in result
    assert not (root / "drafts" / "other.md").exists()
    assert (root / "output" / "other_moved.md").exists()


def test_move_file_missing_source_returns_error(tmp_path):
    root = make_desk(tmp_path)
    result = move_file(root, "drafts/nope.md", "output/nope.md")
    assert "error" in result


def test_move_file_rejects_destination_outside_sandbox(tmp_path):
    root = make_desk(tmp_path)
    result = move_file(root, "drafts/other.md", "../escaped.md")
    assert "error" in result
    assert (root / "drafts" / "other.md").exists()


def test_move_file_creates_destination_parent_dirs(tmp_path):
    root = make_desk(tmp_path)
    result = move_file(root, "drafts/other.md", "output/2026/renamed.md")
    assert "moved_to" in result
    assert (root / "output" / "2026" / "renamed.md").exists()


# -- delete_file ---------------------------------------------------------

def test_delete_file_removes_file(tmp_path):
    root = make_desk(tmp_path)
    result = delete_file(root, "drafts/other.md")
    assert "deleted" in result
    assert not (root / "drafts" / "other.md").exists()


def test_delete_file_missing_file_returns_error(tmp_path):
    root = make_desk(tmp_path)
    result = delete_file(root, "drafts/nope.md")
    assert "error" in result


def test_delete_file_rejects_sandbox_escape(tmp_path):
    root = make_desk(tmp_path)
    result = delete_file(root, "../../outside.txt")
    assert "error" in result
