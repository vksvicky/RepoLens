"""``repolens tui`` — browse P1, P2, and P3. Stdlib curses. Exit 0."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import typer

from repolens.cli.app import app
from repolens.cli.exit_codes import EXIT_BAD_INPUT
from repolens.schema import FindingReport
from repolens.tui_browse import Browser, render_lines

_WINDOWS = (
    "repolens tui needs a curses terminal. On Windows, open the Markdown report."
)


def curses_browse(browser: Browser) -> int:
    """Draw the bands and return 0. A finding does not change that code."""
    import curses

    curses.wrapper(lambda screen: _drive(screen, browser))
    return 0


def _drive(screen: object, browser: Browser) -> None:
    import curses

    while not browser.quit:
        screen.erase()  # type: ignore[attr-defined]
        for index, line in enumerate(render_lines(browser.rows)):
            mark = "> " if index == browser.index else "  "
            screen.addstr(index, 0, mark + line)  # type: ignore[attr-defined]
        key = screen.getkey()  # type: ignore[attr-defined]
        browser.handle(_key_name(key))
        if browser.opened:
            argv = browser.opened.pop()
            curses.def_prog_mode()
            curses.endwin()
            subprocess.run(argv, check=False)
            screen.refresh()  # type: ignore[attr-defined]


def _key_name(key: str) -> str:
    if key in {"KEY_DOWN"}:
        return "down"
    if key in {"KEY_UP"}:
        return "up"
    if key in {"\n", "\r"}:
        return "enter"
    return key


@app.command("tui")
def tui_cmd(
    report: Path = typer.Argument(
        ..., exists=True, readable=True, help="FindingReport JSON"
    ),
    path: Path = typer.Option(Path("."), "--path", help="Repository root for open and suppress"),
) -> None:
    """Browse P1, P2, and P3. Opening this browser does not change exit code 1."""
    if sys.platform == "win32":
        typer.echo(_WINDOWS, err=True)
        raise typer.Exit(code=EXIT_BAD_INPUT)
    if report.suffix.lower() != ".json" or report.name.endswith(".sarif.json"):
        typer.echo("repolens tui needs a FindingReport JSON file.", err=True)
        raise typer.Exit(code=EXIT_BAD_INPUT)
    loaded = FindingReport.model_validate_json(report.read_text(encoding="utf-8"))
    editor = os.environ.get("EDITOR") or "vi"
    curses_browse(Browser(loaded, path.resolve(), editor=editor))
