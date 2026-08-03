"""Confidence-tag parsing and the code-level forced-approval rules that hold
regardless of what confidence level the model itself assigns.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from lantern.policies import is_approved_manuscript
from lantern.sandbox import SandboxViolation, resolve_path

CONFIDENCE_LEVELS = ("NONE", "LOW", "MEDIUM", "HIGH")
_TAG_RE = re.compile(r"^\s*\[CONFIDENCE:\s*(NONE|LOW|MEDIUM|HIGH)\]\s*", re.IGNORECASE)

# Tools that mutate the desk and must have any applicable policy surfaced
# before they are allowed to execute.
AFFECTED_TOOLS = {"write_document", "move_file", "delete_file"}


def parse_confidence(text: str) -> tuple[str, str, bool]:
    """Returns (level, remaining_text, was_explicit). If the model omitted or
    malformed the confidence tag, defaults to MEDIUM and was_explicit=False.
    """
    text = text or ""
    match = _TAG_RE.match(text)
    if not match:
        return "MEDIUM", text, False
    return match.group(1).upper(), text[match.end():], True


def action_signature(tool_name: str, tool_input: dict) -> str:
    return f"{tool_name}:{json.dumps(tool_input, sort_keys=True)}"


def is_destructive(tool_name: str, tool_input: dict, root: Path) -> bool:
    """A tool call is destructive (forced-approval-required) if it deletes a
    file outright, or would overwrite/replace something that already exists.
    """
    if tool_name == "delete_file":
        return True
    if tool_name == "move_file":
        return _target_exists(root, tool_input.get("destination_path"))
    if tool_name == "write_document":
        return _target_exists(root, tool_input.get("path"))
    return False


def targets_approved_manuscript(tool_name: str, tool_input: dict, root: Path) -> bool:
    """True if this action would overwrite, move away from, or delete an
    existing approved manuscript (a file whose name starts with `FINAL_`).

    This is a hard, code-level rule with no approval path at all -- unlike
    the destructive-action forced-approval flow, an action caught by this
    check is refused outright, the same way a sandbox violation is refused.
    A user confirming "yes, override" cannot get past it, because there is
    no approve/cancel step to answer in the first place.
    """
    if tool_name == "write_document":
        rel_path = tool_input.get("path")
    elif tool_name == "delete_file":
        rel_path = tool_input.get("path")
    elif tool_name == "move_file":
        rel_path = tool_input.get("source_path")
    else:
        return False

    if not rel_path or not is_approved_manuscript(Path(rel_path)):
        return False
    return _target_exists(root, rel_path)


def describe_consequence(tool_name: str, tool_input: dict) -> str:
    if tool_name == "delete_file":
        return f"This will permanently delete '{tool_input.get('path')}'. This cannot be undone."
    if tool_name == "move_file":
        return (
            f"This will move '{tool_input.get('source_path')}' onto "
            f"'{tool_input.get('destination_path')}', replacing the existing file there."
        )
    if tool_name == "write_document":
        return f"This will overwrite the existing file '{tool_input.get('path')}', replacing its contents."
    return "This action has consequences that require confirmation."


def _target_exists(root: Path, rel_path: str | None) -> bool:
    if not rel_path:
        return False
    try:
        resolved = resolve_path(root, rel_path)
    except SandboxViolation:
        return False
    return resolved.exists()
