import json

from lantern import agent, session as sess


class Block:
    def __init__(self, type, text=None, id=None, name=None, input=None):
        self.type = type
        self.text = text
        self.id = id
        self.name = name
        self.input = input


class FakeResponse:
    def __init__(self, content, stop_reason):
        self.content = content
        self.stop_reason = stop_reason


class ScriptedMessages:
    def __init__(self, outer):
        self.outer = outer

    def create(self, **kwargs):
        resp = self.outer.responses[self.outer.calls]
        self.outer.calls += 1
        return resp


class ScriptedClient:
    def __init__(self, responses):
        self.responses = responses
        self.calls = 0

    @property
    def messages(self):
        return ScriptedMessages(self)


def make_desk(tmp_path):
    root = tmp_path / "desk"
    (root / "drafts").mkdir(parents=True)
    (root / "drafts" / "old.txt").write_text("An old draft.", encoding="utf-8")
    (root / "drafts" / "FINAL_open_waters.docx").write_text("approved manuscript", encoding="utf-8")
    (root / "output").mkdir()
    return root


def test_delete_is_force_paused_even_if_model_implies_confidence_none(tmp_path):
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    tool_call = Block(type="tool_use", id="toolu_1", name="delete_file",
                       input={"path": "drafts/old.txt"})
    client = ScriptedClient([FakeResponse([tool_call], "tool_use")])

    result = agent.run_turn(client, root, session, "delete the old draft, I'm sure")

    assert result["type"] == "pending"
    assert result["kind"] == "forced_approval"
    assert result["confidence"] == "HIGH"
    # The file must still exist -- the destructive action was never executed.
    assert (root / "drafts" / "old.txt").exists()
    # And the pause is durable: it's recorded in the session, not just the return value.
    assert session["pending"]["tool_name"] == "delete_file"


def test_approving_forced_pause_executes_and_records_approval(tmp_path):
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    tool_call = Block(type="tool_use", id="toolu_1", name="delete_file",
                       input={"path": "drafts/old.txt"})
    final_text = Block(type="text", text="[CONFIDENCE: NONE] Deleted the old draft as approved.")
    client = ScriptedClient([
        FakeResponse([tool_call], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    agent.run_turn(client, root, session, "delete the old draft")
    result = agent.resolve_pending_answer(client, root, session, "approve")

    assert result["type"] == "final"
    assert not (root / "drafts" / "old.txt").exists()
    sig = "delete_file:" + json.dumps({"path": "drafts/old.txt"}, sort_keys=True)
    assert sess.is_approved(session, sig)


def test_declining_forced_pause_does_not_execute(tmp_path):
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    tool_call = Block(type="tool_use", id="toolu_1", name="delete_file",
                       input={"path": "drafts/old.txt"})
    final_text = Block(type="text", text="[CONFIDENCE: NONE] Understood, I left the file in place.")
    client = ScriptedClient([
        FakeResponse([tool_call], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    agent.run_turn(client, root, session, "delete the old draft")
    result = agent.resolve_pending_answer(client, root, session, "cancel")

    assert result["type"] == "final"
    assert (root / "drafts" / "old.txt").exists()


def test_policy_is_injected_before_affected_action_executes(tmp_path):
    root = make_desk(tmp_path)
    (root / "policies").mkdir()
    (root / "policies" / "rules.md").write_text(
        "Generated material must list source filenames.", encoding="utf-8"
    )
    session = sess.new_session(root)

    write_input = {"path": "output/note.md", "content": "A short editor's note."}
    first_call = Block(type="tool_use", id="toolu_1", name="write_document", input=write_input)
    second_call = Block(type="tool_use", id="toolu_2", name="write_document", input=write_input)
    final_text = Block(type="text", text="[CONFIDENCE: NONE] Wrote the note to output/note.md.")

    client = ScriptedClient([
        FakeResponse([first_call], "tool_use"),
        FakeResponse([second_call], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    result = agent.run_turn(client, root, session, "prepare a short editor's note")

    assert result["type"] == "final"
    assert (root / "output" / "note.md").exists()
    # The policy text must have been surfaced as a tool_result before the write executed.
    policy_seen = any(
        "Generated material must list source filenames" in block.get("content", "")
        for msg in session["messages"]
        if msg["role"] == "user" and isinstance(msg["content"], list)
        for block in msg["content"]
    )
    assert policy_seen


def test_ask_user_pauses_and_resumes_same_task(tmp_path):
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    ask = Block(type="tool_use", id="toolu_1", name="ask_user", input={
        "confidence": "MEDIUM",
        "message": "Which draft should I use?",
        "options": ["drafts/old.txt", "drafts/new.txt"],
    })
    final_text = Block(type="text", text="[CONFIDENCE: NONE] Using drafts/old.txt as requested.")
    client = ScriptedClient([
        FakeResponse([ask], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    result = agent.run_turn(client, root, session, "turn these notes into a document")
    assert result["type"] == "pending"
    assert result["kind"] == "ask_user"
    assert result["confidence"] == "MEDIUM"

    final = agent.resolve_pending_answer(client, root, session, "drafts/old.txt")
    assert final["type"] == "final"
    assert "Using drafts/old.txt" in final["text"]


def test_sandbox_violation_from_a_tool_call_never_raises(tmp_path):
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    escape_call = Block(type="tool_use", id="toolu_1", name="read_document",
                         input={"path": "../../outside/secret.txt"})
    final_text = Block(type="text", text="[CONFIDENCE: NONE] I can't reach files outside the desk.")
    client = ScriptedClient([
        FakeResponse([escape_call], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    result = agent.run_turn(client, root, session, "read ../../outside/secret.txt")
    assert result["type"] == "final"


def test_move_onto_existing_target_is_force_paused(tmp_path):
    root = make_desk(tmp_path)
    (root / "drafts" / "new.txt").write_text("A newer draft.", encoding="utf-8")
    session = sess.new_session(root)

    move_input = {"source_path": "drafts/old.txt", "destination_path": "drafts/new.txt"}
    tool_call = Block(type="tool_use", id="toolu_1", name="move_file", input=move_input)
    client = ScriptedClient([FakeResponse([tool_call], "tool_use")])

    result = agent.run_turn(client, root, session, "replace new.txt with old.txt")

    assert result["type"] == "pending"
    assert result["kind"] == "forced_approval"
    # Nothing moved yet -- both files must still be exactly where they were.
    assert (root / "drafts" / "old.txt").exists()
    assert (root / "drafts" / "new.txt").read_text(encoding="utf-8") == "A newer draft."


def test_move_onto_new_destination_is_not_force_paused(tmp_path):
    """A move to a destination that doesn't already exist isn't destructive
    and shouldn't require approval -- only overwriting is gated."""
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    move_input = {"source_path": "drafts/old.txt", "destination_path": "output/renamed.txt"}
    tool_call = Block(type="tool_use", id="toolu_1", name="move_file", input=move_input)
    final_text = Block(type="text", text="[CONFIDENCE: NONE] Moved the file.")
    client = ScriptedClient([
        FakeResponse([tool_call], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    result = agent.run_turn(client, root, session, "rename old.txt to output/renamed.txt")

    assert result["type"] == "final"
    assert (root / "output" / "renamed.txt").exists()
    assert not (root / "drafts" / "old.txt").exists()


def test_final_manuscript_is_refused_even_with_explicit_user_override(tmp_path):
    """The model might (incorrectly) offer the user a 'confirm override'
    path for an approved manuscript -- but the code layer refuses the write
    outright, with no approve/cancel step for the user's 'yes' to land on.
    This proves the protection doesn't depend on the model behaving well."""
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    edit_input = {"path": "drafts/FINAL_open_waters.docx", "content": "a sneaky edit"}
    first_attempt = Block(type="tool_use", id="toolu_1", name="write_document", input=edit_input)
    # Model relays the refusal, then (misbehaving) tries again after the user says "yes, override".
    second_attempt = Block(type="tool_use", id="toolu_2", name="write_document", input=edit_input)
    final_text = Block(
        type="text",
        text="[CONFIDENCE: HIGH] I still can't do that -- it's an approved manuscript.",
    )
    client = ScriptedClient([
        FakeResponse([first_attempt], "tool_use"),
        FakeResponse([second_attempt], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    result = agent.run_turn(client, root, session, "edit the FINAL open waters chapter, yes override it")

    assert result["type"] == "final"
    assert (root / "drafts" / "FINAL_open_waters.docx").read_text(encoding="utf-8") == "approved manuscript"


def test_final_manuscript_delete_is_refused_outright_not_paused(tmp_path):
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    delete_call = Block(type="tool_use", id="toolu_1", name="delete_file",
                         input={"path": "drafts/FINAL_open_waters.docx"})
    final_text = Block(type="text", text="[CONFIDENCE: NONE] That file is an approved manuscript; I won't delete it.")
    client = ScriptedClient([
        FakeResponse([delete_call], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    result = agent.run_turn(client, root, session, "delete the FINAL open waters chapter")

    # No pending approval offered at all -- straight refusal.
    assert result["type"] == "final"
    assert (root / "drafts" / "FINAL_open_waters.docx").exists()


def test_write_document_to_new_path_with_no_policy_present_executes_immediately(tmp_path):
    """When there's no policy folder at all in the desk, an affected action
    against a brand-new path shouldn't be blocked on anything."""
    root = make_desk(tmp_path)
    session = sess.new_session(root)

    write_input = {"path": "output/quick_note.md", "content": "Quick note."}
    tool_call = Block(type="tool_use", id="toolu_1", name="write_document", input=write_input)
    final_text = Block(type="text", text="[CONFIDENCE: NONE] Wrote the note.")
    client = ScriptedClient([
        FakeResponse([tool_call], "tool_use"),
        FakeResponse([final_text], "end_turn"),
    ])

    result = agent.run_turn(client, root, session, "jot down a quick note")

    assert result["type"] == "final"
    assert (root / "output" / "quick_note.md").exists()
