"""Compact terminal summary after a review."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

runner = CliRunner()


def _summary_text(report: object, *, confidence: int = 90, files: int = 10) -> str:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod

    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(confidence, files, report, dry_run=False)  # type: ignore[arg-type]
    return buf.getvalue()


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


def test_print_summary_keeps_collapsed_duplicate_count() -> None:
    from repolens.schema import FindingReport, Summary

    report = FindingReport(
        confidence=75,
        summary=Summary(critical=0, high=1, medium=0, low=0),
        securityAuditConfidence=80,
        rawCriticalHighCount=3,
        rawTotalFindings=5,
    )
    out = _summary_text(report, confidence=75)
    assert "Failed — 1 blocker" in out
    assert "scanners + Fast Brain: 1" in out
    assert "Same issue, counted once" in out
    assert "2 extra reports of issues already counted above" in out
    assert "Gate confidence" not in out
    assert "Why a score is low" not in out
    assert "checklist ids were not counted" not in out


def test_print_summary_names_the_reviewed_project() -> None:
    from repolens.schema import FindingReport, ProvenanceBlock, Summary

    reviewed = Path("/repos/sample-app")
    sha = "abc123def4567890abcdef1234567890abcdef12"
    report = FindingReport(
        confidence=95,
        summary=Summary(),
        provenance=ProvenanceBlock(
            reviewedPath=str(reviewed),
            gitSha=sha,
            gitBranch="main",
            dirtyTree=False,
            repoLensVersion="0.1.3",
        ),
    )
    out = _summary_text(report, confidence=95, files=105)
    assert out.startswith(f"Reviewed: {reviewed.name} · ")
    assert str(reviewed) not in out
    assert sha[:12] in out
    assert "clean" in out
    assert "Local git" in out
    assert "│ Path" not in out
    assert "│ Project" not in out


def test_print_summary_puts_band_counts_on_one_line() -> None:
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
    report = FindingReport(
        confidence=95,
        summary=Summary(),
        securityAuditConfidence=88,
        reliabilityAuditConfidence=95,
        architectureAuditConfidence=83,
        issues=[note],
    )
    text = _summary_text(report, confidence=95)
    assert "Release gate" in text
    assert "Passed — 0 blockers (scanners + Fast Brain: 0; AI suggestions: 1)" in text
    assert "Security audit" in text
    assert "88% audit score · 0 confirmed · 0 AI suggestions · 0 unanswered" in text
    assert "95% audit score · 0 confirmed · 1 AI suggestion · 0 unanswered" in text
    assert "83% audit score · 0 confirmed · 0 AI suggestions · 0 unanswered" in text
    assert "For everyone" not in text
    assert "Model rank" not in text
    assert "Findings total" not in text
    assert "Review score" not in text
    assert "Function is overly complex" not in text
    assert "Checks done = review questions answered, not code quality." in text
    assert "% complete" not in text
    assert "AI suggestions and unanswered checks do not fail the gate." in text
    assert "AI note" not in text
    assert "checklist open" not in text


def test_open_questions_stay_on_the_band_line() -> None:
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
    text = _summary_text(report, confidence=76)
    assert "0/4 checks done · 0 confirmed · 0 AI suggestions · 4 unanswered" in text
    assert "Open checklist questions" not in text
    assert "Read the open questions." not in text
    assert "CI/CD & release durability" not in text
    assert "4 checklist questions were not finished" not in text
    md = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "| Area | Checks done | Findings | Model notes | Open questions | Next step |" in md
    assert "| [Architecture](#p3-architecture-quality) | 0/4 | 0 | 0 | 4 |" in md
    assert "Each open question in a band lowers that band by 4 points" in md


def test_one_open_question_uses_the_compact_count() -> None:
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=96,
        summary=Summary(),
        architectureAuditConfidence=96,
        coverage=CoverageBlock(missed=["arch.documentation"]),
    )
    text = _summary_text(report, confidence=96)
    assert "0/1 checks done · 0 confirmed · 0 AI suggestions · 1 unanswered" in text
    assert "Documentation & onboarding" not in text


def test_band_row_shows_answered_checks_not_the_penalty_score() -> None:
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=0,
        summary=Summary(),
        securityAuditConfidence=90,
        architectureAuditConfidence=0,
        coverage=CoverageBlock(
            covered=["arch.licensing", "arch.documentation", "arch.blast_radius", "sec.secrets"],
            na={"arch.scores": "No scores in this repo.", "sec.upload_path": "No uploads."},
            missed=[f"arch.item{index}" for index in range(23)],
        ),
    )
    text = _summary_text(report, confidence=0)
    assert "4/27 checks done · 0 confirmed · 0 AI suggestions · 23 unanswered" in text
    assert "2/2 checks done · 0 confirmed · 0 AI suggestions · 0 unanswered" in text
    assert "0% audit score" not in text
    assert "0% complete" not in text


def test_findings_and_open_questions_share_the_band_line() -> None:
    from repolens.schema import CoverageBlock, FindingReport, Issue, Severity, Summary

    finding = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.mega_file",
        file="src/report.py",
        line=1,
        title="Mega-file",
        explanation="The file is long.",
        impact="harder to change",
        recommendedFix="split",
        source="heuristic",
    )
    report = FindingReport(
        confidence=80,
        summary=Summary(medium=1),
        securityAuditConfidence=86,
        reliabilityAuditConfidence=81,
        architectureAuditConfidence=90,
        issues=[finding],
        coverage=CoverageBlock(
            missed=[
                "sec.authn_authz",
                "sec.upload_path",
                "rel.concurrency",
                "rel.error_recovery",
            ]
        ),
    )
    report.summary = report.recount_summary()
    text = _summary_text(report, confidence=80)
    assert "0/2 checks done · 0 confirmed · 0 AI suggestions · 2 unanswered" in text
    assert "0/2 checks done · 1 confirmed · 0 AI suggestions · 2 unanswered" in text
    assert "Passed — 0 blockers (scanners + Fast Brain: 1; AI suggestions: 0)" in text
    assert "Findings total" not in text


def test_coverage_and_scope_and_duration_are_single_rows() -> None:
    from repolens.schema import (
        CoverageBlock,
        FindingReport,
        ProvenanceBlock,
        ScannerRun,
        Summary,
    )

    report = FindingReport(
        confidence=0,
        summary=Summary(),
        durationSeconds=2208,
        coverage=CoverageBlock(
            covered=[f"sec.item{index}" for index in range(10)],
            na={f"rel.item{index}": "out of scope" for index in range(7)},
            missed=[f"arch.item{index}" for index in range(35)],
        ),
        provenance=ProvenanceBlock(
            fastBrainFiles=1347,
            llmPackFiles=303,
            fastBrainSeconds=3.8,
        ),
        scannerRuns=[
            ScannerRun(tool="gitleaks", status="ran", durationSeconds=0.8),
            ScannerRun(tool="trivy", status="ran", durationSeconds=148.3),
            ScannerRun(tool="checkov", status="ran", durationSeconds=135.8),
            ScannerRun(tool="semgrep", status="ran", durationSeconds=0.8),
            ScannerRun(tool="osv", status="ran", durationSeconds=0.8),
        ],
    )
    text = _summary_text(report, confidence=0, files=1347)
    assert "Checklist & tools" in text
    assert "17/52 (33%) questions closed · 5/5 scanners ran" in text
    assert "1,347 files · 303 highest-priority read by AI" in text
    assert "36m 48s (Fast Brain 3.8s · Scanners 4m 47s)" in text
    assert "Security time" not in text
    assert "Scanner time" not in text
    assert "Files scanned" not in text
    assert "LLM pack files" not in text
    assert "gitleaks 0.8s" not in text


def test_unlisted_counts_keep_the_band_rows() -> None:
    from repolens.schema import FindingReport, Summary

    report = FindingReport(
        confidence=80,
        summary=Summary(high=1),
        securityAuditConfidence=70,
    )
    text = _summary_text(report, confidence=80)
    assert "Security audit" in text
    assert "70% audit score" in text
    assert "Reliability audit" in text
    assert "not run" in text


def test_print_summary_does_not_list_issue_titles() -> None:
    from repolens.schema import FindingReport, Summary

    listed = FindingReport(
        confidence=90,
        summary=Summary(),
        issues=[_listed_note(i) for i in range(9)],
    )
    listed_text = _summary_text(listed)
    assert "Passed — 0 blockers (scanners + Fast Brain: 0; AI suggestions: 9)" in listed_text
    assert "Listed note 0" not in listed_text
    counted = FindingReport(
        confidence=90,
        summary=Summary(),
        issues=[
            _listed_note(0, severity="MEDIUM", source="heuristic"),
            *[_listed_note(i) for i in range(1, 10)],
        ],
    )
    counted_text = _summary_text(counted)
    assert "Passed — 0 blockers (scanners + Fast Brain: 1; AI suggestions: 9)" in counted_text
    assert "1 confirmed · 9 AI suggestions" in counted_text
    assert "Listed note 0" not in counted_text


def test_print_summary_counts_suppressed_rows() -> None:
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
    text = _summary_text(report, confidence=70, files=1)
    assert "Suppressed" in text
    assert ".repolens-ignore" in text


def test_print_summary_does_not_repeat_the_checklist() -> None:
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=19,
        summary=Summary(),
        architectureAuditConfidence=57,
        coverage=CoverageBlock(missed=["arch.dry"]),
    )
    out = _summary_text(report, confidence=19)
    assert "0/1 checks done · 0 confirmed · 0 AI suggestions · 1 unanswered" in out
    assert "DRY (Don't Repeat Yourself)" not in out
    assert "checklist question was not finished" not in out
    assert "Gate confidence is the lowest band score" not in out


def test_scope_names_file_types_and_skip_rules() -> None:
    from repolens.schema import FindingReport, ProvenanceBlock, Summary

    report = FindingReport(
        confidence=0,
        summary=Summary(),
        provenance=ProvenanceBlock(
            fastBrainFiles=1347,
            llmPackFiles=303,
            scannedKinds=["Python", "MD", "YAML"],
            skipPaths=["scratch.py"],
        ),
    )
    text = _summary_text(report, confidence=0, files=1347)
    assert (
        "1,347 files (Python, MD, YAML) · 303 highest-priority read by AI · skip: scratch.py"
        in text
    )

    counted = FindingReport(
        confidence=0,
        summary=Summary(),
        provenance=ProvenanceBlock(
            fastBrainFiles=1347,
            llmPackFiles=303,
            scannedKinds=["Python", "MD", "YAML", "TOML"],
            skipPaths=[".obsidian", "vendor/", "scratch.py"],
        ),
    )
    counted_text = _summary_text(counted, confidence=0, files=1347)
    assert (
        "1,347 files (Python, MD, YAML…) · 303 highest-priority read by AI · 3 skip rules"
        in counted_text
    )


def test_scope_names_a_change_set_pack() -> None:
    from repolens.schema import ChangeSetBlock, FindingReport, ProvenanceBlock, Summary

    report = FindingReport(
        confidence=0,
        summary=Summary(),
        changeSet=ChangeSetBlock(pathCount=18),
        provenance=ProvenanceBlock(fastBrainFiles=1347, llmPackFiles=303),
    )
    text = _summary_text(report, confidence=0, files=1347)
    assert "1,347 files · 303 changed/related read by AI" in text


def test_scope_names_a_full_ai_pack() -> None:
    from repolens.schema import FindingReport, ProvenanceBlock, Summary

    report = FindingReport(
        confidence=0,
        summary=Summary(),
        provenance=ProvenanceBlock(fastBrainFiles=40, llmPackFiles=40),
    )
    text = _summary_text(report, confidence=0, files=40)
    assert "40 files · 40 also read by AI" in text


def test_scope_names_a_bypassed_ai_pack() -> None:
    from repolens.schema import FindingReport, ProvenanceBlock, Summary

    skipped = FindingReport(
        confidence=0,
        summary=Summary(),
        llmBypassed=True,
        provenance=ProvenanceBlock(fastBrainFiles=1347, llmPackFiles=0),
    )
    skipped_text = _summary_text(skipped, confidence=0, files=1347)
    assert "1,347 files · AI skipped" in skipped_text
    assert "to model" not in skipped_text

    triage = FindingReport(
        confidence=0,
        summary=Summary(),
        provenance=ProvenanceBlock(
            fastBrainFiles=1347,
            llmPackFiles=0,
            llmBypassed=True,
            triageRouting=True,
        ),
    )
    triage_text = _summary_text(triage, confidence=0, files=1347)
    assert "1,347 files · AI skipped (triage clean)" in triage_text
