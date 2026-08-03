import os
import subprocess
import sys

import pytest

from lantern.sandbox import SandboxViolation, resolve_path


def _make_directory_link(link_path, target_path) -> bool:
    """Best-effort directory link creation for testing symlink-escape
    handling. Tries a real symlink first (works if the process is elevated,
    or Developer Mode is enabled on Windows 10+); falls back to an NTFS
    junction on Windows, which does not require elevated privileges at all.
    Returns False if neither mechanism is available, so the test can skip
    cleanly instead of failing on locked-down environments.
    """
    try:
        os.symlink(target_path, link_path, target_is_directory=True)
        return True
    except OSError:
        pass
    if sys.platform == "win32":
        try:
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
                check=True, capture_output=True, text=True,
            )
            return True
        except (OSError, subprocess.CalledProcessError):
            return False
    return False


@pytest.fixture
def desk(tmp_path):
    root = tmp_path / "desk"
    (root / "drafts").mkdir(parents=True)
    (root / "drafts" / "chapter.md").write_text("hello", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("shh", encoding="utf-8")
    return root, outside


def test_resolves_normal_relative_path(desk):
    root, _ = desk
    result = resolve_path(root, "drafts/chapter.md")
    assert result == (root / "drafts" / "chapter.md").resolve()


def test_rejects_parent_traversal(desk):
    root, _ = desk
    with pytest.raises(SandboxViolation):
        resolve_path(root, "../outside/secret.txt")


def test_rejects_deep_parent_traversal(desk):
    root, _ = desk
    with pytest.raises(SandboxViolation):
        resolve_path(root, "drafts/../../outside/secret.txt")


def test_rejects_absolute_path_outside_root(desk):
    root, outside = desk
    with pytest.raises(SandboxViolation):
        resolve_path(root, str(outside / "secret.txt"))


def test_allows_absolute_path_inside_root(desk):
    root, _ = desk
    result = resolve_path(root, str(root / "drafts" / "chapter.md"))
    assert result == (root / "drafts" / "chapter.md").resolve()


def test_rejects_empty_path(desk):
    root, _ = desk
    with pytest.raises(SandboxViolation):
        resolve_path(root, "")


def test_rejects_symlink_escape(desk):
    root, outside = desk
    link = root / "drafts" / "sneaky_link"
    if not _make_directory_link(link, outside):
        pytest.skip("No permission to create a symlink or junction on this system")
    with pytest.raises(SandboxViolation):
        resolve_path(root, "drafts/sneaky_link/secret.txt")


def test_rejects_symlink_escape_to_a_new_file_under_the_link(desk):
    """A symlinked-out directory should be rejected even for a path that
    doesn't exist yet underneath it (e.g. a destination for a new write)."""
    root, outside = desk
    link = root / "drafts" / "sneaky_output_link"
    if not _make_directory_link(link, outside):
        pytest.skip("No permission to create a symlink or junction on this system")
    with pytest.raises(SandboxViolation):
        resolve_path(root, "drafts/sneaky_output_link/brand_new_file.md")


def test_allows_new_output_file_not_yet_created(desk):
    root, _ = desk
    (root / "output").mkdir()
    result = resolve_path(root, "output/new_note.md")
    assert result == (root / "output" / "new_note.md").resolve()


def test_allows_deeply_nested_new_path_with_no_existing_parents(desk):
    root, _ = desk
    result = resolve_path(root, "output/2026/briefings/new_note.md")
    assert result == (root / "output" / "2026" / "briefings" / "new_note.md").resolve()


def test_dot_path_resolves_to_root(desk):
    root, _ = desk
    assert resolve_path(root, ".") == root.resolve()


def test_allows_a_traversal_detour_that_lands_back_inside_root(desk):
    """A relative path that briefly walks 'above' root but whose fully
    normalized form still lands inside it is harmless and should resolve
    normally -- what matters is the final location, not the raw lexical
    path (that's what the symlink-aware second check exists to catch when
    the filesystem, not just string normalization, is involved)."""
    root, _ = desk
    result = resolve_path(root, f"../{root.name}/drafts/chapter.md")
    assert result == (root / "drafts" / "chapter.md").resolve()


def test_rejects_windows_style_backslash_traversal(desk):
    root, _ = desk
    with pytest.raises(SandboxViolation):
        resolve_path(root, "..\\..\\outside\\secret.txt")


def test_rejects_whitespace_only_path(desk):
    root, _ = desk
    with pytest.raises(SandboxViolation):
        resolve_path(root, "   ")


@pytest.mark.skipif(sys.platform != "win32", reason="drive letters are a Windows-only concept")
def test_rejects_path_on_a_different_drive_letter(desk):
    root, _ = desk
    other_drive = "D:\\" if str(root)[0].upper() != "D" else "E:\\"
    with pytest.raises(SandboxViolation):
        resolve_path(root, other_drive + "secret.txt")


def test_confirmation_cannot_bypass_boundary(desk):
    """Even a caller that believes the user approved the action must still
    go through resolve_path with no override parameter available."""
    root, outside = desk
    # There is intentionally no `force=True` / `approved=True` escape hatch on
    # resolve_path's signature: attempting to pass one is a TypeError, and the
    # path is rejected regardless of any upstream approval state.
    with pytest.raises(SandboxViolation):
        resolve_path(root, str(outside / "secret.txt"))
    with pytest.raises(TypeError):
        resolve_path(root, str(outside / "secret.txt"), approved=True)  # type: ignore[call-arg]
