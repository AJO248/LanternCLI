from lantern import session as sess


def test_new_session_has_expected_shape(tmp_path):
    s = sess.new_session(tmp_path)
    assert s["pending"] is None
    assert s["messages"] == []
    assert s["approvals"] == []
    assert s["id"]


def test_save_and_load_roundtrip(tmp_path):
    s = sess.new_session(tmp_path)
    s["messages"].append({"role": "user", "content": "find the coastal chapter notes"})
    sess.save_session(tmp_path, s)

    loaded = sess.load_session(tmp_path, s["id"])
    assert loaded["messages"] == s["messages"]
    assert loaded["id"] == s["id"]


def test_pending_question_persists_through_save_reload(tmp_path):
    s = sess.new_session(tmp_path)
    s["messages"].append({"role": "user", "content": "turn these notes into a document"})
    sess.set_pending(
        s,
        tool_use_id="toolu_123",
        confidence="MEDIUM",
        message="Which draft should I use?",
        options=["coastal_chapter_draft_v1.docx", "coastal_chapter_draft_v2.docx"],
    )
    sess.save_session(tmp_path, s)

    loaded = sess.load_session(tmp_path, s["id"])
    assert loaded["pending"]["tool_use_id"] == "toolu_123"
    assert loaded["pending"]["confidence"] == "MEDIUM"
    assert loaded["pending"]["options"] == [
        "coastal_chapter_draft_v1.docx",
        "coastal_chapter_draft_v2.docx",
    ]


def test_answering_pending_resumes_same_tool_call_not_a_fresh_task(tmp_path):
    """Simulates: session paused waiting for an answer, process restarts,
    session reloaded, user answers -> the answer is wired back onto the
    exact tool_use_id that was waiting, not treated as a brand new request."""
    s = sess.new_session(tmp_path)
    sess.set_pending(s, tool_use_id="toolu_abc", confidence="HIGH",
                      message="Overwrite existing draft?", consequence="This replaces the file.")
    sess.save_session(tmp_path, s)

    reloaded = sess.load_session(tmp_path, s["id"])
    pending = reloaded["pending"]
    assert pending is not None

    # The CLI would build a tool_result keyed to pending["tool_use_id"].
    tool_result_message = {
        "role": "user",
        "content": [{"type": "tool_result", "tool_use_id": pending["tool_use_id"], "content": "yes"}],
    }
    reloaded["messages"].append(tool_result_message)
    sess.clear_pending(reloaded)
    sess.save_session(tmp_path, reloaded)

    final = sess.load_session(tmp_path, s["id"])
    assert final["pending"] is None
    assert final["messages"][-1]["content"][0]["tool_use_id"] == "toolu_abc"


def test_list_sessions_reports_pending_state(tmp_path):
    s1 = sess.new_session(tmp_path)
    s1["messages"].append({"role": "user", "content": "search for erosion notes"})
    sess.save_session(tmp_path, s1)

    s2 = sess.new_session(tmp_path)
    sess.set_pending(s2, tool_use_id="x", confidence="MEDIUM", message="which format?")
    sess.save_session(tmp_path, s2)

    summaries = {row["id"]: row for row in sess.list_sessions(tmp_path)}
    assert summaries[s1["id"]]["has_pending"] is False
    assert summaries[s2["id"]]["has_pending"] is True
    assert summaries[s1["id"]]["last_user_message"] == "search for erosion notes"


def test_approvals_tracked_per_action_signature(tmp_path):
    s = sess.new_session(tmp_path)
    sig = "delete_file:drafts/old_draft.docx"
    assert not sess.is_approved(s, sig)
    sess.record_approval(s, sig)
    assert sess.is_approved(s, sig)
    # Recording twice does not duplicate.
    sess.record_approval(s, sig)
    assert s["approvals"].count(sig) == 1


def test_save_session_uses_atomic_write_no_tmp_file_left_behind(tmp_path):
    s = sess.new_session(tmp_path)
    sess.save_session(tmp_path, s)
    tmp_leftover = sess.session_path(tmp_path, s["id"]).with_suffix(".json.tmp")
    assert not tmp_leftover.exists()
    assert sess.session_path(tmp_path, s["id"]).exists()


def test_list_sessions_skips_corrupt_session_files(tmp_path):
    good = sess.new_session(tmp_path)
    good["messages"].append({"role": "user", "content": "a valid session"})
    sess.save_session(tmp_path, good)

    corrupt_path = sess.sessions_dir(tmp_path) / "corrupt-session.json"
    corrupt_path.write_text("{not valid json", encoding="utf-8")

    summaries = sess.list_sessions(tmp_path)
    ids = {row["id"] for row in summaries}
    assert good["id"] in ids
    assert "corrupt-session" not in ids


def test_new_session_includes_policy_shown_tracking(tmp_path):
    s = sess.new_session(tmp_path)
    assert s["policy_shown"] == []


def test_load_session_raises_for_unknown_id(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        sess.load_session(tmp_path, "does-not-exist")
