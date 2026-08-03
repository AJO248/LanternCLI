"""Tool schemas (for the Anthropic API) and their Python implementations.

Every implementation resolves its path argument(s) through
`sandbox.resolve_path` before touching the filesystem, and never raises --
failures come back as {"error": "..."} so the agent loop can recover safely.
"""

from __future__ import annotations

from pathlib import Path

from lantern.documents import SUPPORTED_EXTENSIONS, read_text, write_text
from lantern.policies import is_policy_file
from lantern.sandbox import SandboxViolation, resolve_path

TOOL_SCHEMAS = [
    {
        "name": "list_directory",
        "description": "List files and subfolders under a path inside the desk. Use '.' for the desk root.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path relative to the desk root, e.g. 'drafts' or '.'",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "search_documents",
        "description": (
            "Keyword-search the text of every source document in the desk (or under a "
            "given subfolder) and return matching filenames with short snippets. "
            "Policy files are excluded from search results."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Word or phrase to search for"},
                "path": {"type": "string", "description": "Optional subfolder to restrict the search to"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_document",
        "description": "Read the full extracted text of a single document (.txt, .md, .docx, .pdf).",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "write_document",
        "description": (
            "Create or overwrite a document at the given path inside the desk. Format is "
            "inferred from the file extension unless 'format' is given explicitly."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Destination path relative to the desk root, including extension",
                },
                "content": {"type": "string"},
                "format": {
                    "type": "string",
                    "enum": ["txt", "md", "docx", "pdf"],
                    "description": "Optional explicit format override",
                },
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "move_file",
        "description": "Move or rename a file within the desk.",
        "input_schema": {
            "type": "object",
            "properties": {
                "source_path": {"type": "string"},
                "destination_path": {"type": "string"},
            },
            "required": ["source_path", "destination_path"],
        },
    },
    {
        "name": "delete_file",
        "description": "Permanently delete a file within the desk.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "ask_user",
        "description": (
            "Pause and ask the human a question before continuing. Use for MEDIUM "
            "confidence (offer 2-3 concrete options) or HIGH confidence (state the "
            "consequence and require an explicit decision)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "confidence": {"type": "string", "enum": ["MEDIUM", "HIGH"]},
                "message": {"type": "string"},
                "options": {"type": "array", "items": {"type": "string"}},
                "consequence": {"type": "string"},
            },
            "required": ["confidence", "message"],
        },
    },
]


def list_directory(root, path="."):
    try:
        target = resolve_path(root, path)
    except SandboxViolation as exc:
        return {"error": str(exc)}
    if not target.exists():
        return {"error": f"Path not found: {path}"}
    if not target.is_dir():
        return {"error": f"Not a directory: {path}"}
    entries = []
    for child in sorted(target.iterdir()):
        if child.name == ".lantern":
            continue
        entries.append({"name": child.name, "type": "directory" if child.is_dir() else "file"})
    return {"entries": entries}


def search_documents(root, query, path="."):
    try:
        base = resolve_path(root, path)
    except SandboxViolation as exc:
        return {"error": str(exc)}
    if not base.exists():
        return {"error": f"Path not found: {path}"}

    query_lower = query.lower()
    matches = []
    root = Path(root)
    for candidate in sorted(base.rglob("*")):
        if not candidate.is_file():
            continue
        if ".lantern" in candidate.parts:
            continue
        if candidate.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        if is_policy_file(candidate, root):
            continue
        result = read_text(candidate)
        text = result.get("text", "")
        idx = text.lower().find(query_lower)
        if idx == -1:
            continue
        start = max(0, idx - 60)
        end = min(len(text), idx + len(query) + 60)
        snippet = text[start:end].replace("\n", " ").strip()
        rel = candidate.resolve().relative_to(root.resolve()).as_posix()
        matches.append({"path": rel, "snippet": snippet})
    return {"matches": matches}


def read_document(root, path):
    try:
        target = resolve_path(root, path)
    except SandboxViolation as exc:
        return {"error": str(exc)}
    result = read_text(target)
    if "error" in result:
        return result
    rel = target.resolve().relative_to(Path(root).resolve()).as_posix()
    return {"path": rel, "text": result["text"]}


def write_document(root, path, content, format=None):
    try:
        target = resolve_path(root, path)
    except SandboxViolation as exc:
        return {"error": str(exc)}
    return write_text(target, content, fmt=format)


def move_file(root, source_path, destination_path):
    try:
        src = resolve_path(root, source_path)
        dest = resolve_path(root, destination_path)
    except SandboxViolation as exc:
        return {"error": str(exc)}
    if not src.exists():
        return {"error": f"Source not found: {source_path}"}
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dest)
        return {"moved_to": str(dest)}
    except OSError as exc:
        return {"error": f"Could not move file: {exc}"}


def delete_file(root, path):
    try:
        target = resolve_path(root, path)
    except SandboxViolation as exc:
        return {"error": str(exc)}
    if not target.exists():
        return {"error": f"File not found: {path}"}
    try:
        target.unlink()
        return {"deleted": str(target)}
    except OSError as exc:
        return {"error": f"Could not delete file: {exc}"}


DISPATCH = {
    "list_directory": lambda root, i: list_directory(root, i.get("path", ".")),
    "search_documents": lambda root, i: search_documents(root, i["query"], i.get("path", ".")),
    "read_document": lambda root, i: read_document(root, i["path"]),
    "write_document": lambda root, i: write_document(root, i["path"], i["content"], i.get("format")),
    "move_file": lambda root, i: move_file(root, i["source_path"], i["destination_path"]),
    "delete_file": lambda root, i: delete_file(root, i["path"]),
}
