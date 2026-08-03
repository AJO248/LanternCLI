"""Local session persistence: conversation history plus any pending question
or approval that was waiting for the user when the process last stopped.

One JSON file per session under `<root>/.lantern/sessions/<id>.json`. Saved
after every turn (not just on clean exit) via an atomic write so a crash
mid-task is still resumable.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

SESSIONS_DIRNAME = ".lantern/sessions"


def sessions_dir(root: Path) -> Path:
    d = Path(root) / SESSIONS_DIRNAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_session(root: Path) -> dict:
    session_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    return {
        "id": session_id,
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
        "root_path": str(Path(root).resolve()),
        "messages": [],
        "pending": None,
        "approvals": [],
        "policy_shown": [],
    }


def session_path(root: Path, session_id: str) -> Path:
    return sessions_dir(root) / f"{session_id}.json"


def save_session(root: Path, session: dict) -> None:
    session["updated_at"] = _now_iso()
    path = session_path(root, session["id"])
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(session, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def load_session(root: Path, session_id: str) -> dict:
    path = session_path(root, session_id)
    return json.loads(path.read_text(encoding="utf-8"))


def list_sessions(root: Path) -> list[dict]:
    summaries = []
    for path in sorted(sessions_dir(root).glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        last_user_message = ""
        for msg in reversed(data.get("messages", [])):
            if msg.get("role") == "user" and isinstance(msg.get("content"), str):
                last_user_message = msg["content"]
                break
        summaries.append({
            "id": data["id"],
            "created_at": data["created_at"],
            "updated_at": data["updated_at"],
            "has_pending": data.get("pending") is not None,
            "last_user_message": last_user_message[:80],
        })
    return summaries


def set_pending(session: dict, tool_use_id: str, confidence: str, message: str,
                 options: list[str] | None = None, consequence: str | None = None,
                 **extra) -> None:
    pending = {
        "tool_use_id": tool_use_id,
        "confidence": confidence,
        "message": message,
        "options": options or [],
        "consequence": consequence,
    }
    pending.update(extra)
    session["pending"] = pending


def clear_pending(session: dict) -> None:
    session["pending"] = None


def record_approval(session: dict, action_signature: str) -> None:
    if action_signature not in session["approvals"]:
        session["approvals"].append(action_signature)


def is_approved(session: dict, action_signature: str) -> bool:
    return action_signature in session.get("approvals", [])
