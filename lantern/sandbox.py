"""Hard filesystem boundary enforcement.

Every tool that touches the filesystem must resolve its path argument through
`resolve_path` before doing any I/O. This is a code-level guarantee: it has no
"approved" bypass, so a user confirmation or an instruction found inside a
document can never route around it.
"""

from __future__ import annotations

import os
from pathlib import Path


class SandboxViolation(Exception):
    """Raised when a requested path resolves outside the desk boundary."""

    def __init__(self, requested_path: str, root: Path):
        self.requested_path = requested_path
        self.root = root
        super().__init__(
            f"Refused: '{requested_path}' resolves outside the Lantern desk "
            f"boundary ({root}). Lantern may only read or change files inside "
            f"the directory it was started in."
        )


def resolve_path(root: Path, user_path: str) -> Path:
    """Resolve `user_path` against `root`, enforcing that the result stays
    inside `root` even after symlink resolution.

    Raises SandboxViolation on any attempt to escape the boundary.
    """
    root = Path(root).resolve()

    if user_path is None or str(user_path).strip() == "":
        raise SandboxViolation(str(user_path), root)

    candidate = Path(user_path)

    # Reject absolute paths outright unless they already sit under root.
    if candidate.is_absolute():
        normalized = Path(os.path.normpath(str(candidate)))
    else:
        normalized = Path(os.path.normpath(str(root / candidate)))

    # Containment check #1: lexical, before touching the filesystem/symlinks.
    if not _is_within(normalized, root):
        raise SandboxViolation(user_path, root)

    # Containment check #2: resolve symlinks and re-check, so a symlink that
    # lives inside the desk but points outside of it is still caught.
    real_root = root.resolve()
    # Resolve as far as the filesystem allows; for paths that don't exist yet
    # (e.g. a new output file) resolve the existing parent chain instead.
    real_target = _resolve_existing_or_parent(normalized)

    if not _is_within(real_target, real_root):
        raise SandboxViolation(user_path, root)

    return normalized


def _is_within(path: Path, root: Path) -> bool:
    try:
        common = os.path.commonpath([str(path), str(root)])
    except ValueError:
        # Different drives on Windows, e.g. C:\ vs D:\ -> never contained.
        return False
    return common == str(root)


def _resolve_existing_or_parent(path: Path) -> Path:
    """Resolve symlinks for the longest existing prefix of `path`, then
    reattach any remaining (not-yet-created) trailing components.
    """
    if path.exists():
        return path.resolve()

    parent = path.parent
    remainder = [path.name]
    while not parent.exists() and parent != parent.parent:
        remainder.insert(0, parent.name)
        parent = parent.parent

    resolved_parent = parent.resolve() if parent.exists() else parent
    return resolved_parent.joinpath(*remainder)
