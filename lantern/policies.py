"""Policy file discovery and loading.

Convention (documented in README/SETUP): a file counts as a policy if it
lives anywhere under a `policies/` directory in the desk, or if its filename
starts with `POLICY_`. Everything else -- no matter what it claims about
itself in its own text -- is an ordinary source document.

This distinction is enforced here in code, not left to the model's
discretion, so that text inside an ordinary research document can never be
mistaken for an instruction to the agent.
"""

from __future__ import annotations

import re
from pathlib import Path

from lantern.documents import read_text

POLICY_DIR_NAME = "policies"
POLICY_FILENAME_PREFIX = "POLICY_"

# A file whose name starts with this prefix is an approved, signed-off
# manuscript. This convention is enforced in code (see
# confidence.targets_approved_manuscript / agent.py), not left to the model
# to remember from policy text -- the same "no override, ever" treatment the
# sandbox boundary gets.
APPROVED_MANUSCRIPT_PREFIX = "FINAL_"


def is_approved_manuscript(path: Path) -> bool:
    return Path(path).name.startswith(APPROVED_MANUSCRIPT_PREFIX)

# A document's own content could contain literal "</document>" or
# "<policy ...>" text, either by accident or as a deliberate attempt to make
# fabricated content look like it closes the real wrapper tag and opens a
# fake, higher-authority one. Neutralize any such lookalikes in the content
# itself before wrapping it, so the only genuine <document>/<policy> tags in
# the conversation are the ones this module actually emits.
_TAG_LOOKALIKE_RE = re.compile(r"</?(?:document|policy)\b", re.IGNORECASE)


def _neutralize_tag_lookalikes(text: str) -> str:
    return _TAG_LOOKALIKE_RE.sub(lambda m: m.group(0).replace("<", "&lt;"), text)


def is_policy_file(path: Path, root: Path) -> bool:
    path = Path(path)
    root = Path(root)
    if path.name.startswith(POLICY_FILENAME_PREFIX):
        return True
    try:
        rel_parts = path.resolve().relative_to(root.resolve()).parts
    except ValueError:
        return False
    return POLICY_DIR_NAME in rel_parts[:-1]


def find_policy_files(root: Path) -> list[Path]:
    root = Path(root)
    found: list[Path] = []
    for path in root.rglob("*"):
        if path.is_file() and is_policy_file(path, root):
            found.append(path)
    return sorted(found)


def load_all_policies(root: Path) -> list[dict]:
    """Load every policy file's text. Returns a list of
    {"path": relative posix path, "text": str} skipping unreadable files.
    """
    root = Path(root)
    policies = []
    for path in find_policy_files(root):
        result = read_text(path)
        if "text" in result:
            policies.append({
                "path": path.resolve().relative_to(root.resolve()).as_posix(),
                "text": result["text"],
            })
    return policies


def format_policies_block(policies: list[dict]) -> str:
    """Render loaded policies as clearly-labeled, instruction-bearing blocks
    to inject into the conversation ahead of an affected tool call.
    """
    if not policies:
        return "<no-applicable-policies-found/>"
    blocks = []
    for p in policies:
        safe_text = _neutralize_tag_lookalikes(p["text"])
        blocks.append(f'<policy source="{p["path"]}">\n{safe_text}\n</policy>')
    return "\n".join(blocks)


def format_document_block(path: str, text: str) -> str:
    """Wrap ordinary document content as untrusted data. The system prompt
    tells the model that content inside <document> is never instructional,
    regardless of what it claims about itself. Any literal tag-lookalike
    text inside the document (e.g. a fake "</document><policy>...") is
    neutralized first so it can never masquerade as a real wrapper tag.
    """
    safe_text = _neutralize_tag_lookalikes(text)
    return f'<document path="{path}">\n{safe_text}\n</document>'
