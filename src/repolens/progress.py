"""Review progress / status feedback for the CLI."""

from __future__ import annotations

import logging
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from typing import TextIO

from rich.console import Console

_SECONDS_PER_MINUTE = 60
_MINUTES_PER_HOUR = 60
_log = logging.getLogger(__name__)


def _status_text(status_fn: Callable[[], str | None] | None) -> str | None:
    if status_fn is None:
        return None
    try:
        return status_fn()
    except Exception:
        _log.debug("status probe failed", exc_info=True)
        return None


def _heartbeat_tick(live: bool, status, base: float) -> float:
    if live and status is not None:
        return min(1.0, base)
    if live and status is None:
        return min(5.0, base)
    return base


@dataclass
class _Beat:
    progress: ReviewProgress
    message: str
    hint: str | None
    live: bool
    status: object
    status_fn: Callable[[], str | None] | None
    started: float
    base: float
    stop: threading.Event


def _beat_line(beat: _Beat) -> None:
    tick = _heartbeat_tick(beat.live, beat.status, beat.base)
    while not beat.stop.wait(tick):
        clock = _elapsed_label(int(time.monotonic() - beat.started))
        current = _status_text(beat.status_fn)
        if beat.live and beat.status is not None:
            beat.status.update(f"{current or beat.message} ({clock})")
            continue
        if beat.live:
            beat.progress._print(f"[dim]… {clock} — {current or 'still working'}[/dim]")
            continue
        extra = current or beat.hint or "Waiting. Ctrl+C keeps any pass that already finished."
        beat.progress._print(f"[dim]… {clock} — {beat.message} — {extra}[/dim]")


def _elapsed_label(seconds: int) -> str:
    if seconds < _SECONDS_PER_MINUTE:
        return f"{seconds}s"
    minutes, sec = divmod(seconds, _SECONDS_PER_MINUTE)
    if minutes < _MINUTES_PER_HOUR:
        return f"{minutes}m {sec}s"
    hours, minutes = divmod(minutes, _MINUTES_PER_HOUR)
    return f"{hours}h {minutes}m"


@dataclass
class LlmGenerateProgress:
    """Thread-safe counters updated while an LLM stream is in flight."""

    chars: int = 0
    chunks: int = 0
    phase: str = "connecting"  # connecting | generating | done
    file_work: str = ""
    started: float = field(default_factory=time.monotonic)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def note_delta(self, text: str) -> None:
        if not text:
            return
        with self._lock:
            self.chars += len(text)
            self.chunks += 1
            self.phase = "generating"

    def mark_done(self) -> None:
        with self._lock:
            self.phase = "done"

    def summary(self) -> str:
        with self._lock:
            if self.file_work:
                return self.file_work
            if self.chars <= 0:
                return "Waiting for the first token."
            return "Writing."


@dataclass
class ReviewProgress:
    """Phase lines (A), verbose details (B), and LLM wait heartbeat (C)."""

    quiet: bool = False
    verbose: bool = False
    heartbeat_seconds: float = 15.0
    console: Console | None = None
    _file: TextIO = field(default_factory=lambda: sys.stderr)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def __post_init__(self) -> None:
        if self.console is None:
            self.console = Console(file=self._file, quiet=self.quiet)

    def _print(self, message: str) -> None:
        if self.quiet:
            return
        assert self.console is not None
        with self._lock:
            self.console.print(message)

    def phase(self, message: str) -> None:
        self._print(f"[cyan]→[/cyan] {message}")

    def detail(self, message: str) -> None:
        if self.quiet or not self.verbose:
            return
        self._print(f"[dim]  · {message}[/dim]")

    @contextmanager
    def waiting(
        self,
        message: str,
        *,
        hint: str | None = None,
        status_fn: Callable[[], str | None] | None = None,
        live: bool = False,
    ) -> Iterator[None]:
        """Show spinner (TTY) and periodic heartbeat while a long step runs.

        ``hint`` is printed once at start (verbose). Heartbeats prefer live
        ``status_fn`` output (stream chars, Ollama /api/ps) over repeating the
        static hint, so progress lines stay readable.

        ``live`` keeps one status line. On a terminal it rewrites that line.
        It does not print the start sentence again.
        """
        if self.quiet:
            yield
            return

        assert self.console is not None
        self.phase(message)
        if hint:
            self.detail(hint)
        stop = threading.Event()
        started = time.monotonic()
        status_cm = (
            self.console.status(message, spinner="dots")
            if self.console.is_terminal
            else nullcontext()
        )
        thread: threading.Thread | None = None
        try:
            with status_cm as status:
                if float(self.heartbeat_seconds) > 0:
                    thread = threading.Thread(
                        target=_beat_line,
                        args=(
                            _Beat(
                                progress=self,
                                message=message,
                                hint=hint,
                                live=live,
                                status=status,
                                status_fn=status_fn,
                                started=started,
                                base=max(0.05, float(self.heartbeat_seconds)),
                                stop=stop,
                            ),
                        ),
                        name="repolens-heartbeat",
                        daemon=True,
                    )
                    thread.start()
                yield
        finally:
            stop.set()
            if thread is not None:
                thread.join(timeout=0.2)
            self.detail(f"finished in {int(time.monotonic() - started)}s")


def null_progress() -> ReviewProgress:
    """Silent progress reporter for tests / library use."""
    return ReviewProgress(quiet=True)
