"""Keyboard browser for P1, P2, and P3. No gate and no curses."""

from __future__ import annotations

from pathlib import Path

from repolens.schema import FindingReport, Issue
from repolens.suppressions import IgnoreAppend, append_ignore_entry

_BANDS = ("P1", "P2", "P3")


def band_rows(report: FindingReport) -> list[tuple[str, Issue]]:
    """P1, then P2, then P3. Each band is ordered by file and line."""
    rows: list[tuple[str, Issue]] = []
    for band in _BANDS:
        matched = [issue for issue in report.issues if issue.priority == band]
        matched.sort(key=lambda issue: (issue.file, issue.line, issue.title))
        rows.extend((band, issue) for issue in matched)
    return rows


_BAND_LABEL = {"P1": "Security", "P2": "Reliability", "P3": "Architecture"}


def render_lines(rows: list[tuple[str, Issue]]) -> list[str]:
    return [
        f"{_BAND_LABEL[band]} {issue.file}:{issue.line} {issue.title}" for band, issue in rows
    ]


def open_argv(issue: Issue, *, editor: str, root: Path) -> list[str]:
    return [editor, f"+{issue.line}", str(root / issue.file)]


def suppress_issue(root: Path, issue: Issue) -> Path:
    """Append the same ignore row ``repolens ignore add`` writes."""
    stable = (issue.stableId or "").strip()
    return append_ignore_entry(
        IgnoreAppend(
            root=root,
            reason="accepted_risk",
            stable_id=stable or None,
            file=None if stable else issue.file,
            category=None if stable else issue.category,
            note="tui",
        )
    )


class Browser:
    """Key handlers for one report. Opening a line records the editor argv."""

    def __init__(self, report: FindingReport, root: Path, *, editor: str = "vi") -> None:
        self.rows = band_rows(report)
        self.index = 0
        self.root = root
        self.editor = editor
        self.opened: list[list[str]] = []
        self.quit = False

    def handle(self, key: str) -> None:
        if key in {"q", "Q"}:
            self.quit = True
            return
        if key in {"j", "down"}:
            self._move(1)
            return
        if key in {"k", "up"}:
            self._move(-1)
            return
        if not self.rows:
            return
        issue = self.rows[self.index][1]
        if key in {"o", "enter"}:
            self.opened.append(open_argv(issue, editor=self.editor, root=self.root))
            return
        if key == "s":
            suppress_issue(self.root, issue)

    def _move(self, step: int) -> None:
        if not self.rows:
            return
        self.index = min(max(self.index + step, 0), len(self.rows) - 1)
