"""Finish-path branches that a scanners-only review does not take."""

from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace

from repolens.config import RepoLensConfig
from repolens.pipeline.run_finish import (
    _attach_butterflies,
    _merge_llm_report,
    _stamp_finished_report,
    _write_finished_report,
)
from repolens.schema import FindingReport, Issue, ScannerRun, Severity, Summary


def _issue(*, file: str = "missing.py") -> Issue:
    return Issue(
        severity=Severity.LOW,
        priority="P3",
        category="demo",
        file=file,
        line=1,
        title="Demo",
        explanation="demo",
        recommendedFix="fix",
        source="heuristic",
    )


def test_deep_merge_keeps_graph_issues_and_scanner_gaps() -> None:
    graph = _issue(file="cycle.py")
    report = FindingReport(confidence=70, summary=Summary(), issues=[])
    state = SimpleNamespace(
        use_deep=True,
        report=report,
        graph_issues=[graph],
        scanner_runs=[ScannerRun(tool="gitleaks", status="ran", findingCount=0)],
        scanner_gaps=["scanner:semgrep missing"],
        triage_plan=SimpleNamespace(triage_hits=2),
        store=None,
    )
    _merge_llm_report(state)
    assert any(issue.file == "cycle.py" for issue in state.report.issues)
    assert state.report.scannerRuns[0].tool == "gitleaks"
    assert "scanner:semgrep missing" in state.report.durabilityGaps
    assert state.report.triageHits == 2
    assert state.report.llmBypassed is False


def test_stamp_records_change_set_and_what_breaks(tmp_path: Path) -> None:
    report = FindingReport(confidence=70, summary=Summary(), issues=[])
    state = SimpleNamespace(
        report=report,
        run_started=time.time(),
        graph_block=None,
        graph_result=None,
        expanded_argv=[],
        change_set_block={"base": "HEAD"},
        what_breaks={"callers": []},
        graph_gaps=[],
        supply_chain=None,
        inventory_notes=[],
        root=tmp_path,
        cfg=RepoLensConfig(),
        heur_result=None,
        fast_brain_file_count=0,
        prog=SimpleNamespace(detail=lambda *_args, **_kwargs: None),
    )
    _stamp_finished_report(state)
    assert state.report.changeSet == {"base": "HEAD"}
    assert state.report.whatBreaks == {"callers": []}


def test_butterfly_keeps_an_issue_when_the_file_cannot_be_read(tmp_path: Path) -> None:
    issue = _issue(file="gone.py")
    kept = _attach_butterflies([issue], tmp_path)
    assert kept == [issue]


def test_butterfly_keeps_an_issue_whose_file_is_not_utf8(tmp_path: Path) -> None:
    (tmp_path / ".coverage").write_bytes(b"SQLite format 3\x00" + b"\x95\x00" * 64)
    issue = _issue(file=".coverage")
    kept = _attach_butterflies([issue], tmp_path)
    assert kept == [issue]


def test_finished_report_tags_git_diff_paths(tmp_path: Path) -> None:
    from repolens.pipeline import ReviewRun
    from repolens.progress import ReviewProgress

    (tmp_path / "app.py").write_text("print(1)\n", encoding="utf-8")
    issue = _issue(file="app.py")
    state = ReviewRun(path=tmp_path, mode="review", config=RepoLensConfig())
    state.root = tmp_path
    state.cfg = RepoLensConfig()
    state.report = FindingReport(confidence=70, summary=Summary(), issues=[issue])
    state.git_diff_requested = True
    state.git_diff_paths = ["app.py"]
    state.git_changed_paths = []
    state.complexity_result = None
    state.graph_result = None
    state.testing_result = None
    state.skip_globs = []
    state.expanded_argv = []
    state.invoked_command = "repolens review"
    state.fast_brain_file_count = 1
    state.llm_pack_file_count = 0
    state.fast_brain_seconds = None
    state.llm_seconds_prov = None
    state.pass_timings = []
    state.triage_plan = None
    state.out = tmp_path / "reports"
    state.fmt = "both"
    state.sarif = False
    state.gitlab_codequality = False
    state.bitbucket_insights = False
    state.record_last_report = False
    state.report_when = None
    state.prog = ReviewProgress()
    result = _write_finished_report(state)
    assert result.report.issues[0].diffStatus == "new"
