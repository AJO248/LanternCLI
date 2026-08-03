"""Small terminal UI helpers: color and a spinner for long-running calls.

Both degrade gracefully: if `colorama` isn't installed, or stdout isn't a
real terminal (e.g. output is being piped to a file to capture a
transcript), color codes and the spinner animation are simply skipped so
captured output stays clean and reproducible.
"""

from __future__ import annotations

import itertools
import sys
import threading
import time

try:
    from colorama import init as _colorama_init
    from colorama import Fore, Style

    _colorama_init()
    _COLORAMA_AVAILABLE = True
except ImportError:
    _COLORAMA_AVAILABLE = False

    class _NullColor:
        def __getattr__(self, _name: str) -> str:
            return ""

    Fore = _NullColor()  # type: ignore[assignment]
    Style = _NullColor()  # type: ignore[assignment]

ENABLED = _COLORAMA_AVAILABLE and sys.stdout.isatty()

CONFIDENCE_COLORS = {
    "NONE": Fore.GREEN,
    "LOW": Fore.CYAN,
    "MEDIUM": Fore.YELLOW,
    "HIGH": Fore.RED,
}


def colorize(text: str, color: str, bold: bool = False) -> str:
    if not ENABLED:
        return text
    prefix = (Style.BRIGHT if bold else "") + color
    return f"{prefix}{text}{Style.RESET_ALL}"


def confidence_tag(level: str) -> str:
    color = CONFIDENCE_COLORS.get(level, Fore.YELLOW)
    return colorize(f"[CONFIDENCE: {level}]", color, bold=True)


class Spinner:
    """A small animated spinner written to stderr while a blocking call
    (an Anthropic API round trip, possibly several in a row) is in flight.
    A no-op when color/animation is disabled, so piped output used to
    capture transcripts is never polluted with spinner frames.
    """

    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼",
              "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, message: str = "Lantern is working"):
        self.message = message
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def __enter__(self) -> "Spinner":
        if ENABLED:
            self._thread = threading.Thread(target=self._spin, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc_info) -> None:
        if self._thread is not None:
            self._stop.set()
            self._thread.join()
            width = len(self.message) + 4
            sys.stderr.write("\r" + " " * width + "\r")
            sys.stderr.flush()

    def _spin(self) -> None:
        for frame in itertools.cycle(self.FRAMES):
            if self._stop.is_set():
                break
            sys.stderr.write(f"\r{Fore.CYAN}{frame} {self.message}...{Style.RESET_ALL}")
            sys.stderr.flush()
            time.sleep(0.08)
