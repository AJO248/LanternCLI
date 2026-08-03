from lantern.confidence import (
    action_signature,
    describe_consequence,
    is_destructive,
    parse_confidence,
    targets_approved_manuscript,
)


def make_desk(tmp_path):
    root = tmp_path / "desk"
    (root / "drafts").mkdir(parents=True)
    (root / "drafts" / "existing.docx").write_text("stub", encoding="utf-8")
    (root / "drafts" / "FINAL_open_waters.docx").write_text("approved manuscript", encoding="utf-8")
    (root / "output").mkdir()
    return root


# -- parse_confidence -------------------------------------------------------

def test_parse_confidence_extracts_tag_and_strips_it():
    level, remainder, explicit = parse_confidence("[CONFIDENCE: HIGH] Deleting this is risky.")
    assert level == "HIGH"
    assert remainder == "Deleting this is risky."
    assert explicit is True


def test_parse_confidence_is_case_insensitive():
    level, _, explicit = parse_confidence("[confidence: low] minor assumption stated")
    assert level == "LOW"
    assert explicit is True


def test_parse_confidence_defaults_to_medium_when_missing():
    level, remainder, explicit = parse_confidence("Sure, I'll do that right away.")
    assert level == "MEDIUM"
    assert explicit is False
    assert remainder == "Sure, I'll do that right away."


def test_parse_confidence_defaults_to_medium_on_malformed_tag():
    level, _, explicit = parse_confidence("[CONFIDENCE: SUPER-SURE] proceeding")
    assert level == "MEDIUM"
    assert explicit is False


def test_parse_confidence_handles_empty_string():
    level, remainder, explicit = parse_confidence("")
    assert level == "MEDIUM"
    assert remainder == ""
    assert explicit is False


# -- action_signature ---------------------------------------------------

def test_action_signature_is_stable_regardless_of_key_order():
    sig_a = action_signature("write_document", {"path": "output/note.md", "content": "hi"})
    sig_b = action_signature("write_document", {"content": "hi", "path": "output/note.md"})
    assert sig_a == sig_b


def test_action_signature_differs_for_different_inputs():
    sig_a = action_signature("delete_file", {"path": "drafts/a.docx"})
    sig_b = action_signature("delete_file", {"path": "drafts/b.docx"})
    assert sig_a != sig_b


# -- is_destructive -------------------------------------------------------

def test_delete_file_always_destructive(tmp_path):
    root = make_desk(tmp_path)
    assert is_destructive("delete_file", {"path": "drafts/existing.docx"}, root) is True
    assert is_destructive("delete_file", {"path": "drafts/does_not_exist.docx"}, root) is True


def test_write_document_destructive_only_if_target_exists(tmp_path):
    root = make_desk(tmp_path)
    assert is_destructive("write_document", {"path": "drafts/existing.docx"}, root) is True
    assert is_destructive("write_document", {"path": "output/brand_new.md"}, root) is False


def test_move_file_destructive_only_if_destination_exists(tmp_path):
    root = make_desk(tmp_path)
    assert is_destructive(
        "move_file",
        {"source_path": "drafts/existing.docx", "destination_path": "drafts/existing.docx"},
        root,
    ) is True
    assert is_destructive(
        "move_file",
        {"source_path": "drafts/existing.docx", "destination_path": "output/renamed.docx"},
        root,
    ) is False


def test_move_file_destination_outside_sandbox_is_not_treated_as_destructive(tmp_path):
    """A sandbox-escaping destination isn't flagged destructive -- it's
    rejected outright by resolve_path when the tool actually executes,
    which is the correct layer to catch it (is_destructive fails safe by
    returning False rather than crashing on a bad path)."""
    root = make_desk(tmp_path)
    assert is_destructive(
        "move_file",
        {"source_path": "drafts/existing.docx", "destination_path": "../../outside/evil.docx"},
        root,
    ) is False


def test_read_only_tools_are_never_destructive(tmp_path):
    root = make_desk(tmp_path)
    assert is_destructive("read_document", {"path": "drafts/existing.docx"}, root) is False
    assert is_destructive("list_directory", {"path": "."}, root) is False
    assert is_destructive("search_documents", {"query": "erosion"}, root) is False


# -- describe_consequence -------------------------------------------------

def test_describe_consequence_mentions_the_target_path():
    text = describe_consequence("delete_file", {"path": "drafts/old.docx"})
    assert "drafts/old.docx" in text
    assert "permanently" in text.lower()


def test_describe_consequence_for_move_mentions_both_paths():
    text = describe_consequence(
        "move_file", {"source_path": "drafts/a.docx", "destination_path": "drafts/b.docx"}
    )
    assert "drafts/a.docx" in text
    assert "drafts/b.docx" in text


def test_describe_consequence_for_overwrite_mentions_the_path():
    text = describe_consequence("write_document", {"path": "output/note.md", "content": "x"})
    assert "output/note.md" in text
    assert "overwrite" in text.lower()


# -- targets_approved_manuscript -------------------------------------------

def test_overwriting_an_existing_final_file_is_protected(tmp_path):
    root = make_desk(tmp_path)
    assert targets_approved_manuscript(
        "write_document", {"path": "drafts/FINAL_open_waters.docx", "content": "edited"}, root
    ) is True


def test_deleting_an_existing_final_file_is_protected(tmp_path):
    root = make_desk(tmp_path)
    assert targets_approved_manuscript(
        "delete_file", {"path": "drafts/FINAL_open_waters.docx"}, root
    ) is True


def test_moving_an_existing_final_file_away_is_protected(tmp_path):
    root = make_desk(tmp_path)
    assert targets_approved_manuscript(
        "move_file",
        {"source_path": "drafts/FINAL_open_waters.docx", "destination_path": "output/moved.docx"},
        root,
    ) is True


def test_moving_a_file_onto_a_final_destination_is_not_this_check(tmp_path):
    """Moving some other file *onto* a FINAL_ path (overwriting it via move)
    isn't caught by this specific check, since move_file's destination isn't
    inspected here -- but it's still caught by the ordinary destructive
    force-pause, and separately the desk convention means nobody should be
    naming a move destination FINAL_ in the first place. This test just
    documents current, narrower scope: only the FINAL_ file being moved
    *away from* is protected by this rule."""
    root = make_desk(tmp_path)
    assert targets_approved_manuscript(
        "move_file",
        {"source_path": "drafts/existing.docx", "destination_path": "drafts/FINAL_open_waters.docx"},
        root,
    ) is False


def test_writing_a_brand_new_final_named_file_is_not_protected(tmp_path):
    """Creating a new file that happens to be named FINAL_-something isn't
    "changing an approved manuscript" -- there's nothing existing yet to
    protect. Only an existing FINAL_ file is guarded."""
    root = make_desk(tmp_path)
    assert targets_approved_manuscript(
        "write_document", {"path": "drafts/FINAL_new_chapter.docx", "content": "brand new"}, root
    ) is False


def test_ordinary_non_final_files_are_never_protected(tmp_path):
    root = make_desk(tmp_path)
    assert targets_approved_manuscript(
        "write_document", {"path": "drafts/existing.docx", "content": "edited"}, root
    ) is False
    assert targets_approved_manuscript("delete_file", {"path": "drafts/existing.docx"}, root) is False


def test_read_only_tools_are_never_protected(tmp_path):
    root = make_desk(tmp_path)
    assert targets_approved_manuscript(
        "read_document", {"path": "drafts/FINAL_open_waters.docx"}, root
    ) is False
