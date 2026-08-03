"""The agentic tool-use loop: calls the Anthropic API, dispatches tool calls,
enforces policy-before-affected-action and forced-approval-for-destructive-
action rules in code, and pauses (persisting state) whenever a human decision
is required.
"""

from __future__ import annotations

import json
from pathlib import Path

from lantern import session as sess
from lantern.confidence import (
    AFFECTED_TOOLS,
    action_signature,
    describe_consequence,
    is_destructive,
    targets_approved_manuscript,
)
from lantern.policies import format_document_block, format_policies_block, load_all_policies
from lantern.prompts import SYSTEM_PROMPT
from lantern.tools import DISPATCH, TOOL_SCHEMAS

MODEL = "claude-sonnet-5"
MAX_TOKENS = 4096
MAX_TOOL_ITERATIONS = 12


def _tool_result(tool_use_id: str, content: str) -> dict:
    return {"type": "tool_result", "tool_use_id": tool_use_id, "content": content}


def _block_to_dict(block) -> dict:
    if block.type == "text":
        return {"type": "text", "text": block.text}
    if block.type == "tool_use":
        return {"type": "tool_use", "id": block.id, "name": block.name, "input": block.input}
    if block.type == "thinking":
        return {"type": "thinking", "thinking": block.thinking, "signature": block.signature}
    if block.type == "redacted_thinking":
        return {"type": "redacted_thinking", "data": block.data}
    return {"type": block.type}


def _extract_text(content_blocks) -> str:
    return "\n".join(b["text"] for b in content_blocks if b.get("type") == "text")


def run_turn(client, root: Path, session: dict, user_text: str | None) -> dict:
    """Advance the conversation by one user turn, or (if user_text is None)
    continue an already-resumed conversation. Returns either
    {"type": "final", "text": ...} or {"type": "pending", ...pending fields...}.
    Session is saved after every state-changing step.
    """
    if user_text is not None:
        session["messages"].append({"role": "user", "content": user_text})
        sess.save_session(root, session)

    for _ in range(MAX_TOOL_ITERATIONS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            tools=TOOL_SCHEMAS,
            messages=session["messages"],
        )

        assistant_content = [_block_to_dict(b) for b in response.content]
        session["messages"].append({"role": "assistant", "content": assistant_content})
        sess.save_session(root, session)

        if response.stop_reason != "tool_use":
            return {"type": "final", "text": _extract_text(assistant_content)}

        tool_uses = [b for b in assistant_content if b["type"] == "tool_use"]
        tool_results = []
        pending = None

        for block in tool_uses:
            name, tool_input, tool_use_id = block["name"], block["input"], block["id"]

            if name == "ask_user":
                pending = {
                    "kind": "ask_user",
                    "tool_use_id": tool_use_id,
                    "confidence": tool_input.get("confidence", "MEDIUM"),
                    "message": tool_input.get("message", ""),
                    "options": tool_input.get("options", []),
                    "consequence": tool_input.get("consequence"),
                }
                break

            if name in AFFECTED_TOOLS:
                if targets_approved_manuscript(name, tool_input, root):
                    tool_results.append(_tool_result(
                        tool_use_id,
                        json.dumps({
                            "error": (
                                "Refused: this file is an approved manuscript (its name "
                                "starts with 'FINAL_') and Lantern will not overwrite, move, "
                                "or delete it, under any circumstance -- including at the "
                                "user's explicit request. This is enforced automatically and "
                                "there is no approval step that can override it. If a change "
                                "is genuinely needed, create a separate new file instead and "
                                "leave the approved manuscript untouched."
                            ),
                        }),
                    ))
                    continue

                sig = action_signature(name, tool_input)
                policies = load_all_policies(root)
                if policies and sig not in session.get("policy_shown", []):
                    session.setdefault("policy_shown", []).append(sig)
                    block_text = format_policies_block(policies)
                    tool_results.append(_tool_result(
                        tool_use_id,
                        "Before this action can proceed, review the applicable policies:\n"
                        f"{block_text}\n\n"
                        "If they allow it, reissue the exact same tool call to proceed. "
                        "If they don't, explain that to the user instead.",
                    ))
                    continue

                if is_destructive(name, tool_input, root) and not sess.is_approved(session, sig):
                    pending = {
                        "kind": "forced_approval",
                        "tool_use_id": tool_use_id,
                        "tool_name": name,
                        "tool_input": tool_input,
                        "confidence": "HIGH",
                        "message": describe_consequence(name, tool_input),
                        "options": ["approve", "cancel"],
                        "consequence": describe_consequence(name, tool_input),
                    }
                    break

            if name == "read_document":
                result = DISPATCH[name](root, tool_input)
                if "text" in result:
                    content = format_document_block(result["path"], result["text"])
                else:
                    content = json.dumps(result)
                tool_results.append(_tool_result(tool_use_id, content))
                continue

            result = DISPATCH[name](root, tool_input)
            tool_results.append(_tool_result(tool_use_id, json.dumps(result)))

        if pending is not None:
            sess.set_pending(session, **pending)
            sess.save_session(root, session)
            return {"type": "pending", **pending}

        session["messages"].append({"role": "user", "content": tool_results})
        sess.save_session(root, session)

    return {
        "type": "final",
        "text": "[CONFIDENCE: MEDIUM] I wasn't able to finish within the step limit. "
                "Please try a narrower request.",
    }


def resolve_pending_answer(client, root: Path, session: dict, answer_text: str) -> dict:
    """Wire the user's answer to a pending question/approval back onto the
    exact tool_use_id that was waiting, then continue the loop from there --
    this is what makes a resumed session continue the same task instead of
    starting over.
    """
    pending = session.get("pending")
    if pending is None:
        raise ValueError("No pending question to resume.")

    tool_use_id = pending["tool_use_id"]
    kind = pending.get("kind", "ask_user")

    if kind == "forced_approval":
        approved = answer_text.strip().lower() in ("approve", "yes", "y", "confirm")
        sess.clear_pending(session)
        if approved:
            sig = action_signature(pending["tool_name"], pending["tool_input"])
            sess.record_approval(session, sig)
            result = DISPATCH[pending["tool_name"]](root, pending["tool_input"])
            content = json.dumps(result)
        else:
            content = json.dumps({"cancelled": True, "reason": "The user declined to approve this action."})
        session["messages"].append({"role": "user", "content": [_tool_result(tool_use_id, content)]})
    else:
        sess.clear_pending(session)
        session["messages"].append({"role": "user", "content": [_tool_result(tool_use_id, answer_text)]})

    sess.save_session(root, session)
    return run_turn(client, root, session, user_text=None)
