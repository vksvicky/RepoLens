"""Summary lines the review prints after the table."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

runner = CliRunner()

def test_print_summary_includes_gate_adequacy_one_liner() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.report import GATE_ADEQUACY_ONE_LINER
    from repolens.schema import FindingReport, Summary

    report = FindingReport(
        confidence=75,
        summary=Summary(critical=0, high=1, medium=0, low=0),
        securityAuditConfidence=80,
        rawCriticalHighCount=3,
        rawTotalFindings=5,
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=120)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(75, 10, report, dry_run=False)
    out = buf.getvalue()
    assert "Gate confidence in the table" in out
    assert "how complete this review was" in out
    assert "* Gate confidence" not in out
    assert GATE_ADEQUACY_ONE_LINER not in out
    assert "Unique Critical/High" not in out
    assert "Same issue, counted once" in out
    assert "2 extra reports of issues already counted above" in out
    assert "not retained" not in out
    assert "tool rows evaluated" not in out
    assert "1 high" in out
    assert out.count("Release gate failed.") == 1


def test_print_summary_names_the_reviewed_project() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import FindingReport, ProvenanceBlock, Summary

    reviewed = Path("/repos/sample-app")
    sha = "abc123def4567890abcdef1234567890abcdef12"
    branch = "main"
    report = FindingReport(
        confidence=95,
        summary=Summary(),
        provenance=ProvenanceBlock(
            reviewedPath=str(reviewed),
            gitSha=sha,
            gitBranch=branch,
            dirtyTree=False,
            repoLensVersion="0.1.3",
        ),
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=120)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(95, 105, report, dry_run=False)
    out = buf.getvalue()
    assert out.startswith(f"Reviewed: {reviewed.name} · {reviewed}")
    assert reviewed.name in out
    assert str(reviewed) in out
    assert sha[:12] in out
    assert "clean" in out
    assert "Local git" in out


def test_print_summary_names_model_notes_outside_the_gate_counts() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import FindingReport, Issue, Severity, Summary

    note = Issue(
        severity=Severity.HIGH,
        priority="P2",
        category="arch.readability_complexity",
        file="src/app.py",
        line=4,
        title="Function is overly complex",
        explanation="The model estimated a high score.",
        impact="harder to change",
        recommendedFix="split",
        codeExample="def smaller():\n    return 1\n",
        source="llm",
    )
    report = FindingReport(confidence=95, summary=Summary(), issues=[note])
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(95, 10, report, dry_run=False)
    text = buf.getvalue()
    _assert_notes_stay_out_of_the_gate(text)
    _assert_notes_name_the_three_areas(text)


def _assert_notes_stay_out_of_the_gate(text: str) -> None:
    sentence = (
        "The release gate passed. The notes are a reading list for a person. "
        "They do not hold the release."
    )
    assert text.count(sentence) == 1
    assert "Gate passed — 0 blockers (0 confirmed items, 1 AI review note)." in text
    assert "For leadership" not in text
    assert "For architects" not in text
    assert "For developers" not in text
    assert "What to fix" not in text
    assert "Scanner gate" not in text
    assert "Release gate passed." in text
    assert "Review completeness 95%." in text
    assert "Issues identified" not in text
    assert "Function is overly complex" not in text


def _assert_notes_name_the_three_areas(text: str) -> None:
    assert "Reliability" in text
    assert "Security" in text
    assert "Architecture" in text
    assert "Gate confidence" in text
    assert "Summary" in text
    assert "Read the notes. They do not hold the release." in text
    assert "Has issues" not in text
    assert "Gate high" not in text
    assert "2 high" not in text


def test_terminal_review_completeness_uses_the_checklist_fraction() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=49,
        summary=Summary(),
        coverage=CoverageBlock(
            covered=[f"sec.item{index}" for index in range(30)],
            na={f"rel.item{index}": "out of scope" for index in range(10)},
            missed=[f"arch.item{index}" for index in range(12)],
        ),
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(49, 10, report, dry_run=False)
    text = buf.getvalue()
    assert "Review completeness 40/52 (77%)." in text
    assert "Review completeness 49%." not in text
    assert "Gate confidence" in text


def _listed_note(index: int, *, severity: str = "LOW", source: str = "llm") -> object:
    from repolens.schema import Issue

    return Issue(
        severity=severity,
        priority="P2",
        category="rel.edge_cases",
        file=f"src/note_{index}.py",
        line=index + 1,
        title=f"Listed note {index}",
        explanation="A model note.",
        impact="harder to change",
        recommendedFix="Read it in the report.",
        source=source,
    )


def _summary_text(report: object) -> str:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod

    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(90, 10, report, dry_run=False)  # type: ignore[arg-type]
    return buf.getvalue()


def _assert_rank(text: str, label: str, phrase: str) -> None:
    assert label in text
    assert phrase in text
    assert "Seriousness" not in text


def test_area_row_carries_its_audit_percentage() -> None:
    from repolens.schema import FindingReport, Summary

    report = FindingReport(
        confidence=83,
        summary=Summary(),
        securityAuditConfidence=88,
        reliabilityAuditConfidence=95,
        architectureAuditConfidence=83,
        issues=[_listed_note(0)],
    )
    text = _summary_text(report)
    assert "88%. 0 confirmed items, 0 review notes. Nothing in this area" in text
    assert "95%. 0 confirmed items, 1 review note." in text
    assert "83%. 0 confirmed items, 0 review notes. Nothing in this area" in text
    assert "Security audit" not in text
    assert "Reliability audit" not in text
    assert "Architecture audit" not in text
    assert "Gate confidence" in text


def test_open_questions_are_named_beside_the_band_score() -> None:
    from repolens.report import render_markdown
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=76,
        summary=Summary(),
        securityAuditConfidence=88,
        reliabilityAuditConfidence=95,
        architectureAuditConfidence=76,
        coverage=CoverageBlock(
            missed=[
                "arch.ci_durability",
                "arch.documentation",
                "arch.iac_cloud",
                "arch.licensing",
            ]
        ),
    )
    text = _summary_text(report)
    assert "76% — 4 open questions lower this score." in text
    architecture = text.split("Architecture", 1)[1].split("Project", 1)[0]
    assert "Nothing in this area" not in architecture
    assert "Read the open questions." in architecture
    assert "CI/CD & release durability" not in text
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert (
        "4 open questions lower this score: "
        "CI/CD & release durability, Documentation & onboarding, "
        "IaC / cloud misconfig, Licensing & compliance."
    ) in md
    assert "Each open question in a band lowers that band by 4 points" in md


def test_one_open_question_uses_the_singular() -> None:
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=96,
        summary=Summary(),
        architectureAuditConfidence=96,
        coverage=CoverageBlock(missed=["arch.documentation"]),
    )
    text = _summary_text(report)
    assert "96% — 1 open question lowers this score." in text
    assert "Documentation & onboarding" not in text


def test_unlisted_counts_keep_the_audit_rows() -> None:
    from repolens.schema import FindingReport, Summary

    report = FindingReport(
        confidence=80,
        summary=Summary(high=1),
        securityAuditConfidence=70,
    )
    text = _summary_text(report)
    assert "Security audit" in text
    assert "70%" in text
    assert "Reliability audit" in text
    assert "not run" in text


def test_print_summary_lists_fewer_than_ten_issues_and_counts_from_ten() -> None:
    from repolens.schema import FindingReport, Summary

    listed = FindingReport(
        confidence=90,
        summary=Summary(),
        issues=[_listed_note(i) for i in range(9)],
    )
    listed_text = _summary_text(listed)
    assert "Gate passed — 0 blockers (0 confirmed items, 9 AI review notes)." in listed_text
    assert "Issues identified" not in listed_text
    _assert_rank(listed_text, "Model rank", "9 Low — does not fail the release")
    assert "Listed note 0" not in listed_text
    assert "Listed note 8" not in listed_text
    assert "Each issue is listed in the report." not in listed_text

    counted = FindingReport(
        confidence=90,
        summary=Summary(),
        issues=[
            _listed_note(0, severity="MEDIUM", source="heuristic"),
            *[_listed_note(i) for i in range(1, 10)],
        ],
    )
    counted_text = _summary_text(counted)
    ten = "Gate passed — 0 blockers (1 confirmed item, 9 AI review notes)."
    assert ten in counted_text
    assert "1 confirmed item, 9 review notes." in counted_text
    assert counted_text.count("1 confirmed item, 9 review notes.") == 1
    _assert_rank(counted_text, "Confirmed", "1 Medium — does not fail the release")
    _assert_rank(counted_text, "Model rank", "9 Low — does not fail the release")
    assert counted_text.count(ten) == 1
    assert "Each issue is listed in the report." not in counted_text
    assert "Listed note 0" not in counted_text
    assert "Listed note 9" not in counted_text


def test_print_summary_counts_suppressed_rows() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import FindingReport, Issue, Severity, Summary, SuppressedIssue

    issue = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="Security",
        file="a.py",
        line=1,
        title="Ignored advisory",
        explanation="Accepted.",
        recommendedFix="None required.",
    )
    report = FindingReport(
        confidence=70,
        summary=Summary(),
        suppressedIssues=[
            SuppressedIssue(issue=issue, reason="accepted risk", mechanism="ignore_file")
        ],
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=120)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(70, 1, report, dry_run=False)
    assert "Suppressed" in buf.getvalue()
    assert ".repolens-ignore" in buf.getvalue()


def test_print_summary_points_at_the_checklist_instead_of_repeating_it() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=19,
        summary=Summary(),
        architectureAuditConfidence=57,
        coverage=CoverageBlock(missed=["arch.dry"]),
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(19, 10, report, dry_run=False)
    out = buf.getvalue()
    assert "1 checklist question was not finished" in out
    assert "explained under Review questions in the report" in out
    assert out.index("Gate confidence in the table") < out.index(
        "checklist question was not finished"
    )
    assert "DRY (Don't Repeat Yourself)" not in out
    assert "Re-run" not in out
