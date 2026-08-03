import time

from lantern import ui


def test_colorize_returns_plain_text_when_disabled(monkeypatch):
    monkeypatch.setattr(ui, "ENABLED", False)
    assert ui.colorize("hello", ui.Fore.RED) == "hello"


def test_colorize_wraps_text_when_enabled(monkeypatch):
    monkeypatch.setattr(ui, "ENABLED", True)
    result = ui.colorize("hello", ui.Fore.RED)
    assert "hello" in result
    if ui._COLORAMA_AVAILABLE:
        assert result != "hello"


def test_confidence_tag_contains_the_level_text():
    for level in ("NONE", "LOW", "MEDIUM", "HIGH"):
        tag = ui.confidence_tag(level)
        assert f"CONFIDENCE: {level}" in tag


def test_confidence_tag_falls_back_for_unknown_level(monkeypatch):
    monkeypatch.setattr(ui, "ENABLED", True)
    # An unrecognized level shouldn't crash -- it just gets a default color.
    tag = ui.confidence_tag("UNKNOWN")
    assert "CONFIDENCE: UNKNOWN" in tag


def test_spinner_is_a_no_op_when_disabled(monkeypatch):
    monkeypatch.setattr(ui, "ENABLED", False)
    with ui.Spinner("testing") as spinner:
        assert spinner._thread is None
    # No thread was ever started, so nothing to join / no crash on exit.


def test_spinner_starts_and_stops_cleanly_when_enabled(monkeypatch):
    monkeypatch.setattr(ui, "ENABLED", True)
    with ui.Spinner("testing") as spinner:
        assert spinner._thread is not None
        time.sleep(0.05)  # let it spin at least one frame
    assert not spinner._thread.is_alive()


def test_spinner_does_not_raise_on_immediate_exit(monkeypatch):
    monkeypatch.setattr(ui, "ENABLED", True)
    with ui.Spinner("fast"):
        pass  # exits almost immediately after starting
