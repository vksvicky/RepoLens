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
)
from repolens.schema import (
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

