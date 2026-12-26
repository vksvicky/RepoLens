"""Report layout and trust checks split from test_report_trust.py."""

from __future__ import annotations

from pathlib import Path

from repolens.coverage import CoverageResult
from repolens.issue_hygiene import drop_unmeasured_mega_claims
from repolens.metrics_explain import low_audit_explanations
from repolens.plan_tiers import render_plan_tiers
from repolens.schema import (
    ChangeSetBlock,
    CoverageBlock,
    FindingReport,
    Issue,
    ScannerRun,
    Summary,
)


def _issue(
    *,
    source: str,
    file: str = "src/app.py",
    line: int = 1,
    severity: str = "LOW",
    title: str = "Note",
    category: str = "arch.kiss",
    explanation: str = "A note.",
    priority: str = "P3",
    impact: str = "",
    code_example: str = "",
) -> Issue:
    return Issue(
        severity=severity,  # type: ignore[arg-type]
        priority=priority,  # type: ignore[arg-type]
        category=category,
        file=file,
        line=line,
        title=title,
        explanation=explanation,
        recommendedFix="Read it.",
        impact=impact,
        codeExample=code_example,
        source=source,  # type: ignore[arg-type]
    )


def test_phantom_llm_path_is_dropped_and_a_real_file_is_kept(tmp_path: Path) -> None:
    from repolens.issue_hygiene import drop_phantom_files

    real = tmp_path / "src" / "repolens" / "report.py"
    real.parent.mkdir(parents=True)
    real.write_text("x = 1\n", encoding="utf-8")
    phantom = _issue(
        source="llm",
        file="src/utils/old_module.py",
        title="Dead Code Detected",
    )
    other = _issue(
        source="llm",
        file="src/services/user_service.py",
        line=15,
        title="Code Duplication Detected",
    )
    kept = _issue(source="llm", file="src/repolens/report.py", title="A real note")
    placeholder = _issue(source="llm", file="N/A", title="No file")
    measured = _issue(source="heuristic", file="src/missing_but_measured.py")
    result = drop_phantom_files(
        [phantom, other, kept, placeholder, measured],
        root=tmp_path,
    )
    assert result == [kept, measured]


def test_heading_splits_the_gate_from_checklist_coverage() -> None:
    from repolens.report import render_markdown

    report = FindingReport(
        confidence=31,
        summary=Summary(),
        scannerRuns=[
            ScannerRun(tool="gitleaks", status="ran"),
            ScannerRun(tool="semgrep", status="ran"),
            ScannerRun(tool="osv", status="ran"),
            ScannerRun(tool="trivy", status="ran"),
            ScannerRun(tool="checkov", status="ran"),
        ],
        coverage=CoverageBlock(
            covered=[f"sec.item_{index}" for index in range(43)],
            na={"sec.xss": "No HTTP surface in pack"},
            missed=[f"arch.item_{index}" for index in range(8)],
        ),
    )
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    head = md.split("## Gate verdict", 1)[0]
    assert "**Deterministic gate:** passed (5/5 scanners, 0 critical or high items)." in head
    assert "**Checklist coverage:** 85%. 44/52 answered or out of scope (8 not answered)." in head
    assert head.index("**Deterministic gate:**") < head.index("**Checklist coverage:**")


def test_low_score_points_at_the_checklist_section() -> None:
    report = FindingReport(
        confidence=31,
        summary=Summary(),
        securityAuditConfidence=100,
        reliabilityAuditConfidence=95,
        architectureAuditConfidence=63,
        coverage=CoverageBlock(missed=["arch.kiss", "arch.dry"]),
    )
    text = "\n".join(low_audit_explanations(report))
    assert "See Review questions." in text
    assert "See Coverage." not in text


def test_plan_omits_an_empty_structural_heading_and_numbers_hotspots() -> None:
    class Hotspot:
        function = "merge_graph_results"
        file = "src/graph.py"
        line = 10
        cyclomatic = 30
        cognitive = 31

    text = "\n".join(render_plan_tiers([], [], [Hotspot(), Hotspot()]))
    assert "### Complexity to simplify" in text
    assert "Structural:" not in text
    assert "1. `merge_graph_results`" in text
    assert "2. `merge_graph_results`" in text


def test_change_set_names_git_paths_apart_from_neighbours() -> None:
    from repolens.report_sections import _render_change_set_section

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        changeSet=ChangeSetBlock(
            base="main",
            pathCount=93,
            gitPathCount=91,
            paths=["src/app.py"],
            note="Slow Brain restricted to git change-set",
        ),
    )
    text = "\n".join(_render_change_set_section(report))
    assert "**Git paths:** 91" in text
    assert "**Model pack paths:** 93" in text
    assert "**Git paths:** 93" not in text


def test_answered_supply_chain_names_the_scanners_not_a_finding() -> None:
    from repolens.report import render_markdown
    from repolens.schema import CoverageBlock

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        coverage=CoverageBlock(
            covered=["sec.deps_supply_chain"],
            coveredNotes={
                "sec.deps_supply_chain": (
                    "OSV and Trivy ran. The supply-chain section records that result."
                )
            },
            na={
                "arch.scores": (
                    "This review does not emit 1–10 scores. "
                    "The gate and the three band scores are the review numbers."
                )
            },
        ),
    )
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "Dependencies & supply chain (sec.deps_supply_chain). OSV and Trivy ran." in md
    assert "A finding in this report covers this question" not in md
    assert "### Not answered" not in md
    assert "does not emit 1–10 scores" in md


def test_why_link_is_omitted_when_no_score_is_low() -> None:
    from repolens.report import render_markdown

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        securityAuditConfidence=93,
        reliabilityAuditConfidence=95,
        architectureAuditConfidence=91,
    )
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "## Metrics" in md
    assert "[Why](#why-a-score-is-low)" not in md
    assert "### Why a score is low" not in md
    assert "[Review questions](#review-questions)" in md


def test_diff_status_is_stored_on_the_issue() -> None:
    from repolens.changeset import tag_findings_for_changeset

    touched = _issue(source="heuristic", file="src/new.py")
    older = _issue(source="heuristic", file="src/old.py", line=2)
    tag_findings_for_changeset([touched, older], ["src/new.py"])
    assert touched.introducedInDiff is True
    assert touched.diffStatus == "new"
    assert older.diffStatus == "baseline"


def test_mega_file_note_is_dropped_when_fast_brain_counted_none() -> None:
    note = _issue(
        source="llm",
        title="Mega-file report.py",
        explanation="report.py is 501 lines and is a mega-file.",
    )
    kept = _issue(source="llm", file="src/other.py", title="A real design note")
    assert drop_unmeasured_mega_claims([note, kept], mega_file_count=0) == [kept]
    assert drop_unmeasured_mega_claims([note], mega_file_count=1) == [note]
    assert drop_unmeasured_mega_claims([note], mega_file_count=None) == [note]


def test_testing_inventory_points_at_the_what_breaks_gap() -> None:
    from repolens.report import render_markdown
    from repolens.schema import ProvenanceBlock, TestingInventoryBlock

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        testing=TestingInventoryBlock(testFileCount=2, testCaseCount=4, lineCoveragePercent=82.5),
        whatBreaks={"callersWithoutTests": ["src/app.py", "src/cli.py"]},
        provenance=ProvenanceBlock(dirtyTree=True, gitSha="abc123"),
    )
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "| Line coverage | 82.5% |" in md
    assert "| Changed with callers, no importing test | 2 |" in md
    assert "Those changed files are listed under What breaks." in md
    assert "not a clean tagged commit" in md


def test_summary_counts_confirmed_items_and_review_notes_apart() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        issues=[
            _issue(source="heuristic", severity="MEDIUM"),
            _issue(source="llm", file="src/note.py", line=2),
        ],
    )
    counted = report.recount_summary()
    assert counted.medium == 1
    assert counted.confirmed == 1
    assert counted.reviewNotes == 1


def test_pack_scoped_excuse_does_not_close_an_operations_item() -> None:
    from repolens.coverage import reopen_pack_scoped_ops

    coverage = CoverageResult(
        na={
            "rel.concurrency": "Not designed for concurrent execution in this diff pack",
            "rel.error_recovery": "No recovery code in the reviewed files",
            "arch.observability": "No logging in the provided files",
            "arch.a11y": "No HTML surface in this desktop app",
        }
    )
    reopen_pack_scoped_ops(coverage)
    assert set(coverage.missed) == {
        "rel.concurrency",
        "rel.error_recovery",
        "arch.observability",
    }
    assert "arch.a11y" in coverage.na


def test_json_report_persists_diff_status(tmp_path: Path) -> None:
    from repolens.report import write_json_report

    issue = _issue(source="heuristic")
    issue.introducedInDiff = True
    report = FindingReport(confidence=80, summary=Summary(), issues=[issue])
    path = write_json_report(report, tmp_path, mode="review")
    saved = path.read_text(encoding="utf-8")
    assert '"diffStatus": "new"' in saved
    assert '"confirmed": 1' in saved
    assert '"reviewNotes": 0' in saved


def test_leadership_reading_is_in_the_report() -> None:
    from repolens.report import render_markdown

    report = FindingReport(confidence=80, summary=Summary(), issues=[])
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "### For leadership" in md
    assert "### For developers" in md
    assert "## Review notes" not in md


def test_zero_confirmed_developers_skip_the_empty_plan() -> None:
    from repolens.report import render_markdown

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        issues=[_issue(source="llm", title="A note")],
        whatBreaks={"callersWithoutTests": ["src/changed.py"]},
    )
    report.summary = report.recount_summary()
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    start = md.index("### For developers")
    paragraph = md[start:].split("\n\n", 2)[1]
    assert "0 confirmed items, which do not fail the release" not in paragraph
    assert paragraph.startswith("0 confirmed items,")
    assert "Start with [What breaks](#what-breaks)." in paragraph
    assert "Plan to fix" not in paragraph


def test_medium_hotspots_do_not_reopen_an_empty_plan() -> None:
    from repolens.report import render_markdown
    from repolens.schema import ComplexityBlock, ComplexityHotspot

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        issues=[_issue(source="llm", title="A note")],
        whatBreaks={"callersWithoutTests": ["src/changed.py"]},
        complexity=ComplexityBlock(
            hotspots=[
                ComplexityHotspot(
                    file="src/app.py",
                    function="wide",
                    line=4,
                    cyclomatic=14,
                    cognitive=24,
                )
            ]
        ),
    )
    report.summary = report.recount_summary()
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    start = md.index("### For developers")
    paragraph = md[start:].split("\n\n", 2)[1]
    assert "_No confirmed fixes and no complexity rows._" in md
    assert "Start with [What breaks](#what-breaks)." in paragraph
    assert "Plan to fix" not in paragraph


def test_raw_total_matches_issues_after_placeholder_notes_drop(tmp_path: Path) -> None:
    from repolens.issue_hygiene import drop_phantom_files
    from repolens.scanners.sca import sync_raw_total_findings

    real = tmp_path / "src" / "app.py"
    real.parent.mkdir(parents=True)
    real.write_text("x = 1\n", encoding="utf-8")
    kept = _issue(source="llm", file="src/app.py", title="A real note")
    placeholder = _issue(source="llm", file="N/A", title="No file")
    report = FindingReport(
        confidence=70,
        summary=Summary(),
        issues=[kept, placeholder],
        rawTotalFindings=2,
        rawCriticalHighCount=0,
    )
    report.issues = drop_phantom_files(report.issues, root=tmp_path)
    report.summary = report.recount_summary()
    sync_raw_total_findings(report)
    assert [issue.title for issue in report.issues] == ["A real note"]
    assert report.rawTotalFindings == 1


def test_raw_total_keeps_a_recorded_sca_collapse() -> None:
    from repolens.scanners.sca import note_added_raw_findings, sync_raw_total_findings

    high = _issue(source="heuristic", title="Collapsed advisory")
    high.severity = "HIGH"  # type: ignore[assignment]
    high.impact = "blocks release"
    high.codeExample = "fix()"
    report = FindingReport(
        confidence=40,
        summary=Summary(high=1),
        issues=[high],
        rawTotalFindings=3,
        rawCriticalHighCount=2,
    )
    sync_raw_total_findings(report)
    assert report.rawTotalFindings == 3
    extra = _issue(source="llm", title="Later note")
    report.issues = list(report.issues) + [extra]
    note_added_raw_findings(report, [extra])
    assert report.rawTotalFindings == 4
    empty = FindingReport(confidence=10, summary=Summary())
    assert sync_raw_total_findings(empty).rawTotalFindings is None
