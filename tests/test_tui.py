"""Browse P1, P2, and P3 without changing the gate exit code."""

from __future__ import annotations

import sys
from pathlib import Path

from typer.testing import CliRunner

from repolens.cli import app
from repolens.schema import FindingReport, Issue, Severity, Summary
from repolens.tui_browse import Browser, band_rows, render_lines

runner = CliRunner()


def _issue(priority: str, file: str, line: int, title: str) -> Issue:
    if priority == "P1":
        return Issue(
            severity=Severity.HIGH,
            priority="P1",
            category="sec.x",
            file=file,
            line=line,
            title=title,
            explanation="e",
            impact="known",
            recommendedFix="r",
            codeExample="# x\n",
            stableId="fp-p1",
        )
    severity = Severity.MEDIUM if priority == "P2" else Severity.LOW
    return Issue(
        severity=severity,
        priority=priority,  # type: ignore[arg-type]
        category="rel.x",
        file=file,
        line=line,
        title=title,
        explanation="e",
        recommendedFix="r",
        stableId=f"fp-{priority}",
    )


def _report() -> FindingReport:
    return FindingReport(
        confidence=50,
        summary=Summary(high=1, medium=1, low=1),
        issues=[
            _issue("P3", "src/c.py", 9, "low"),
            _issue("P1", "src/a.py", 4, "high"),
            _issue("P2", "src/b.py", 2, "med"),
        ],
    )


def test_browser_lists_p1_then_p2_then_p3() -> None:
    lines = render_lines(band_rows(_report()))
    assert [line.split()[0] for line in lines] == ["Security", "Reliability", "Architecture"]
    assert not lines[0].startswith("P1 ")
    assert "src/a.py:4" in lines[0]
    assert "src/b.py:2" in lines[1]
    assert "src/c.py:9" in lines[2]


def test_open_key_names_file_and_line(tmp_path: Path) -> None:
    browser = Browser(_report(), tmp_path, editor="vi")
    browser.handle("o")
    assert browser.opened == [["vi", "+4", str(tmp_path / "src" / "a.py")]]


def test_suppress_key_appends_the_ignore_row(tmp_path: Path) -> None:
    browser = Browser(_report(), tmp_path, editor="vi")
    browser.handle("s")
    text = (tmp_path / ".repolens-ignore").read_text(encoding="utf-8")
    assert "fp-p1" in text
    assert "accepted_risk" in text


def test_opening_the_browser_does_not_exit_1(tmp_path: Path, monkeypatch) -> None:
    report = tmp_path / "reports"
    report.mkdir()
    path = report / "gate.json"
    path.write_text(_report().model_dump_json(), encoding="utf-8")
    monkeypatch.setattr("repolens.cli.commands_tui.curses_browse", lambda *_a, **_k: 0)
    result = runner.invoke(app, ["tui", str(path), "--path", str(tmp_path)])
    assert result.exit_code == 0, result.output


def test_windows_tui_exits_2(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "gate.json"
    path.write_text(_report().model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(sys, "platform", "win32")
    result = runner.invoke(app, ["tui", str(path), "--path", str(tmp_path)])
    assert result.exit_code == 2
    assert "On Windows, open the Markdown report." in result.output
