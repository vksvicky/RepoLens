"""Report numbers a reader can trust: one verdict, no echoed notes, no empty stubs."""

from __future__ import annotations

from pathlib import Path

from repolens.coverage import (
    CoverageResult,
    answer_measured_checklist,
    close_unscored_checklist,
    is_lazy_na_reason,
)
from repolens.issue_hygiene import (
    drop_llm_echoes,
    drop_overlapping_llm_notes,
    drop_testing_denials,
    drop_unmeasured_mega_claims,
)
from repolens.metrics_explain import low_audit_explanations
from repolens.plan_tiers import render_plan_tiers
from repolens.schema import (
    ChangeSetBlock,
    CoverageBlock,
    FindingReport,
    Issue,
    ScannerRun,
    Severity,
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


def test_repeated_model_titles_gain_the_function_name(tmp_path: Path) -> None:
    """Five cards with one title are hard to scan. The function name tells them apart."""
    from repolens.issue_hygiene import disambiguate_repeated_titles

    source = tmp_path / "src" / "app.py"
    source.parent.mkdir()
    source.write_text(
        "def render_report():\n"
        "    return 1\n"
        "\n"
        "def write_html():\n"
        "    return 2\n",
        encoding="utf-8",
    )
    shared = "Complex function with multiple control paths"
    first = _issue(
        source="llm",
        file="src/app.py",
        line=1,
        title=shared,
        category="arch.readability_complexity",
    )
    second = _issue(
        source="llm",
        file="src/app.py",
        line=4,
        title=shared,
        category="arch.readability_complexity",
    )
    unique = _issue(source="llm", file="src/app.py", line=1, title="A different note")
    measured = _issue(source="heuristic", file="src/app.py", line=1, title=shared)
    kept = disambiguate_repeated_titles(
        [first, second, unique, measured],
        root=tmp_path,
    )
    assert kept[0].title == f"{shared} (render_report)"
    assert kept[1].title == f"{shared} (write_html)"
    assert kept[2].title == "A different note"
    assert kept[3].title == shared


def test_llm_echo_on_the_same_line_is_dropped_and_cannot_raise_severity() -> None:
    measured = _issue(
        source="heuristic",
        file="src/repolens/graph/change_svg.py",
        line=233,
        severity="LOW",
        title="Function '_arrow' has 7 parameters",
        category="heuristic.parameter_list",
    )
    echo = _issue(
        source="llm",
        file="src/repolens/graph/change_svg.py",
        line=233,
        severity="MEDIUM",
        title="Function '_arrow' has too many parameters",
    )
    other = _issue(source="llm", file="src/other.py", line=4, title="A different note")
    kept = drop_llm_echoes([measured, echo, other])
    assert kept == [measured, other]
    assert kept[0].severity == Severity.LOW


def test_overlapping_llm_titles_on_one_line_keep_the_checklist_category() -> None:
    checklist = _issue(
        source="llm",
        file="src/repolens/llm/bedrock.py",
        line=262,
        severity="HIGH",
        priority="P2",
        category="rel.error_recovery",
        title="Lack of Error Handling for HTTP Response Content",
        impact="A caller can miss a failed response.",
        code_example="if response.status_code >= 400: raise RuntimeError(response.text)",
    )
    invented = _issue(
        source="llm",
        file="src/repolens/llm/bedrock.py",
        line=262,
        severity="CRITICAL",
        priority="P1",
        category="security.vulnerability",
        title="Lack of Error Handling for HTTP Response Content in analyze_bedrock",
        impact="A caller can miss a failed response.",
        code_example="if response.status_code >= 400: raise RuntimeError(response.text)",
    )
    kept = drop_overlapping_llm_notes([invented, checklist])
    assert kept == [checklist]


def test_title_case_duplicates_on_one_line_collapse() -> None:
    edge = _issue(
        source="llm",
        file="src/repolens/heuristics/gitignore_secrets.py",
        line=1,
        category="rel.edge_cases",
        title="Edge cases not handled in _gitignore_covers function",
    )
    solid_edge = _issue(
        source="llm",
        file="src/repolens/heuristics/gitignore_secrets.py",
        line=1,
        category="arch.solid_srp",
        title="Edge Cases Not Handled in _gitignore_covers",
    )
    recovery = _issue(
        source="llm",
        file="src/repolens/heuristics/gitignore_secrets.py",
        line=1,
        category="rel.error_recovery",
        title="Error recovery not robust in find_gitignore_secret_gaps function",
    )
    solid_recovery = _issue(
        source="llm",
        file="src/repolens/heuristics/gitignore_secrets.py",
        line=1,
        category="arch.solid_srp",
        title="Error Recovery Not Robust in find_gitignore_secret_gaps",
    )
    kept = drop_overlapping_llm_notes([edge, solid_edge, recovery, solid_recovery])
    assert kept == [edge, recovery]


def test_exact_llm_titles_and_other_lines_stay_for_the_later_rename() -> None:
    same_a = _issue(
        source="llm",
        title="Same title",
        line=1,
        category="rel.error_recovery",
    )
    same_b = _issue(
        source="llm",
        title="Same title",
        line=1,
        category="security.vulnerability",
    )
    other_line = _issue(
        source="llm",
        title="Same title extra",
        line=2,
        category="security.vulnerability",
    )
    measured = _issue(source="heuristic", title="Same title", line=1)
    kept = drop_overlapping_llm_notes([same_a, same_b, other_line, measured])
    assert kept == [same_a, same_b, other_line, measured]


def test_testing_denial_is_dropped_only_when_cases_were_counted() -> None:
    denial = _issue(
        source="llm",
        title="Lack of Comprehensive Testing",
        explanation="The project lacks comprehensive testing.",
        category="arch.testing",
    )
    kept = _issue(source="llm", title="A real design note", file="src/other.py")
    assert drop_testing_denials([denial, kept], test_case_count=1382) == [kept]
    assert drop_testing_denials([denial], test_case_count=0) == [denial]


def test_defect_statement_is_not_a_valid_does_not_apply() -> None:
    reason = (
        "The code does not include comprehensive error handling and recovery mechanisms"
    )
    assert is_lazy_na_reason(reason) is True
    assert is_lazy_na_reason("No SQL/ORM usage in provided files") is False


def test_supply_chain_is_answered_when_osv_or_trivy_ran() -> None:
    coverage = CoverageResult(missed=["sec.deps_supply_chain"])
    answer_measured_checklist(
        coverage,
        [ScannerRun(tool="osv", status="ran"), ScannerRun(tool="trivy", status="ran")],
    )
    assert coverage.covered == ["sec.deps_supply_chain"]
    assert "sec.deps_supply_chain" not in coverage.missed
    assert "OSV and Trivy ran" in coverage.covered_notes["sec.deps_supply_chain"]

    untouched = CoverageResult(missed=["sec.deps_supply_chain"])
    answer_measured_checklist(untouched, [ScannerRun(tool="osv", status="skipped")])
    assert untouched.missed == ["sec.deps_supply_chain"]


def test_score_question_does_not_apply_when_the_review_emits_no_scores() -> None:
    coverage = CoverageResult(missed=["arch.scores", "arch.kiss"])
    answer_measured_checklist(coverage, [])
    close_unscored_checklist(coverage)
    assert coverage.na["arch.scores"].startswith("This review does not emit 1–10 scores.")
    assert coverage.missed == ["arch.kiss"]

    answered = CoverageResult(covered=["arch.scores"], missed=["arch.kiss"])
    answer_measured_checklist(answered, [])
    close_unscored_checklist(answered)
    assert answered.covered == ["arch.scores"]
    assert "arch.scores" not in answered.na


def test_closed_checklist_id_leaves_durability_gaps() -> None:
    from repolens.coverage import drop_closed_checklist_gaps
    from repolens.report import render_markdown

    gaps = [
        "coverage:arch.scores: missed — neither issue nor N/A",
        "arch.scores: missed — neither issue nor N/A",
        "coverage:arch.kiss: missed — neither issue nor N/A",
        "coverage:arch.testing: N/A — no test runner in this tree",
        "ci missing a log",
    ]
    kept = drop_closed_checklist_gaps(gaps, missed={"arch.kiss"})
    assert kept == [
        "coverage:arch.kiss: missed — neither issue nor N/A",
        "coverage:arch.testing: N/A — no test runner in this tree",
        "ci missing a log",
    ]
    report = FindingReport(
        confidence=70,
        summary=Summary(),
        durabilityGaps=gaps,
        coverage=CoverageBlock(
            missed=["arch.kiss"],
            na={"arch.scores": "This review does not emit 1–10 scores."},
        ),
    )
    section = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    durability = section.split("## Durability gaps", 1)[1].split("## Review questions", 1)[0]
    assert "arch.scores" not in durability
    assert "ci missing a log" in durability


def test_one_durability_line_per_unanswered_checklist_id() -> None:
    from repolens.coverage import drop_closed_checklist_gaps

    gaps = [
        "rel.error_recovery: Some exceptions are swallowed in the pack.",
        "rel.error_recovery",
        "coverage:rel.error_recovery: missed — neither issue nor N/A",
        "ci missing a log",
    ]
    kept = drop_closed_checklist_gaps(gaps, missed={"rel.error_recovery"})
    assert kept == [
        "rel.error_recovery: Some exceptions are swallowed in the pack.",
        "ci missing a log",
    ]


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
    assert result == [kept, placeholder, measured]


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
