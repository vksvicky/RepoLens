"""G1: import-graph lane wired into run_review and Markdown report."""

from __future__ import annotations

from pathlib import Path

from repolens.pipeline import ReviewRun, run_review
from repolens.progress import ReviewProgress
from repolens.report import render_markdown
from repolens.schema import FindingReport, GraphBlock, Summary

FIXTURES = Path(__file__).parent / "fixtures"


def test_scanners_only_includes_graph_findings(tmp_path: Path) -> None:
    root = FIXTURES / "graph_cycle_pkg"
    result = run_review(ReviewRun(
        path=root,
        mode="sentinel",
        scanners="off",
        scanners_only=True,
        out_dir=tmp_path / "reports",
        fmt="json",
        progress=ReviewProgress(quiet=True),
    ))
    assert result.report.graph is not None
    assert result.report.graph.cycleCount >= 1
    assert any(i.source == "graph" for i in result.report.issues)


def test_markdown_renders_import_graph_section() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        graph=GraphBlock(
            status="ok",
            cyclicity=4,
            cycleCount=1,
            moduleCount=2,
            packageCount=1,
        ),
    )
    md = render_markdown(report, mode="sentinel", commit_go="go", push_go="go")
    assert "## Module dependencies" in md
    assert "## Import graph" not in md
    assert "| Cyclicity | 4 |" in md
    assert "| Cycle groups | 1 |" in md
    assert "modules that import each other" in md
    quiet = FindingReport(
        confidence=80,
        summary=Summary(),
        graph=GraphBlock(status="ok", cyclicity=0, cycleCount=0, moduleCount=250, packageCount=12),
    )
    quiet_md = render_markdown(quiet, mode="sentinel", commit_go="go", push_go="go")
    assert "## Module dependencies" in quiet_md
    assert "## Import graph" not in quiet_md
    assert "| Modules | 250 |" in quiet_md
    assert "| Cycle groups | 0 |" in quiet_md
    assert "no cycle groups" in quiet_md
