"""Gate counts stay separate from model notes and repeated scanner reports."""

from __future__ import annotations

from repolens.report import format_collapsed_duplicates, render_markdown
from repolens.report_brief_md import brief_payload
from repolens.report_html import render_full_report_html
from repolens.schema import (
    ComplexityBlock,
    ComplexityHotspot,
    CoverageBlock,
    FindingReport,
    GraphBlock,
    Issue,
    Severity,
    Summary,
)


def test_collapsed_duplicates_note_only_when_tools_overlap() -> None:
    plain = FindingReport(
        confidence=50,
        summary=Summary(critical=0, high=2, medium=0, low=0),
    )
    assert format_collapsed_duplicates(plain) is None

    same = FindingReport(
        confidence=50,
        summary=Summary(critical=1, high=1, medium=0, low=0),
        rawCriticalHighCount=2,
    )
    assert format_collapsed_duplicates(same) is None

    collapsed = FindingReport(
        confidence=50,
        summary=Summary(critical=0, high=2, medium=0, low=0),
        rawCriticalHighCount=4,
        rawTotalFindings=6,
    )
    assert format_collapsed_duplicates(collapsed) == (
        "2 extra reports of issues already counted above"
    )
    once = FindingReport(
        confidence=50,
        summary=Summary(critical=0, high=1, medium=0, low=0),
        rawCriticalHighCount=2,
    )
    assert format_collapsed_duplicates(once) == (
        "1 extra report of an issue already counted above"
    )
    note = Issue(
        severity=Severity.HIGH,
        priority="P2",
        category="rel.edge_cases",
        file="src/repolens/na_truth.py",
        line=31,
        title="Complex control flow",
        explanation="The model described a long function.",
        impact="harder to change",
        recommendedFix="split",
        codeExample="def smaller():\n    return 1\n",
        source="llm",
    )
    notes_only = FindingReport(
        confidence=50,
        summary=Summary(),
        rawCriticalHighCount=2,
        issues=[note, note.model_copy(update={"file": "scripts/generate_learn_file_notes.py"})],
    )
    assert format_collapsed_duplicates(notes_only) is None


def test_collapsed_duplicates_stay_quiet_when_no_critical_or_high_remains() -> None:
    """A leftover raw tally is not already counted when Critical and High are empty."""
    medium = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.mega_file",
        file="src/repolens/report_html.py",
        line=1,
        title="Mega-file: src/repolens/report_html.py has 553 lines",
        explanation="The file is long.",
        impact="harder to change",
        recommendedFix="split",
        codeExample="x = 1\n",
        source="heuristic",
    )
    report = FindingReport(
        confidence=76,
        summary=Summary(critical=0, high=0, medium=2, low=0),
        rawCriticalHighCount=2,
        rawTotalFindings=12,
        issues=[medium],
    )
    assert format_collapsed_duplicates(report) is None
    md = render_markdown(report, mode="review", commit_go="go", push_go="no-go")
    assert "Same issue, counted once" not in md
    html = render_full_report_html(report, markdown=md)
    assert "Same issue, counted once" not in html


def test_render_markdown_mentions_merge_without_a_combined_severity() -> None:
    report = FindingReport(
        confidence=60,
        summary=Summary(critical=0, high=2, medium=1, low=0),
        rawCriticalHighCount=4,
        rawTotalFindings=6,
        securityAuditConfidence=70,
    )
    md = render_markdown(report, mode="review", commit_go="go", push_go="no-go")
    assert "Same issue, counted once" in md
    assert "2 extra reports of issues already counted above" in md
    assert "not retained" not in md
    assert "tool rows evaluated" not in md
    assert "Unique Critical/High" not in md
    assert "2 high, 1 medium" in md


def test_empty_review_says_nothing_was_recorded() -> None:
    from repolens.report_brief import audit_outcome

    report = FindingReport(confidence=100, summary=Summary())
    assert audit_outcome(report).startswith("Nothing was recorded.")


def test_confirmed_high_is_the_rank_that_fails_the_release() -> None:
    from repolens.report_brief import rank_label, review_brief, seriousness_line

    high = Issue(
        severity="HIGH",
        priority="P1",
        category="sec.example",
        file="src/app.py",
        line=1,
        title="Open redirect",
        explanation="The host is not checked.",
        impact="A user can be sent off site.",
        recommendedFix="Allow only known hosts.",
        codeExample="return redirect(url)\n",
        source="heuristic",
    )
    report = FindingReport(confidence=90, summary=Summary(), issues=[high])
    report.summary = report.recount_summary()
    brief = review_brief(report)
    security = next(row for row in brief.for_product if row.area == "Security")
    assert brief.release_gate == "Failed"
    assert security.action == "Fix the confirmed Critical or High items"
    assert brief.for_everyone.startswith("Has issues. The release gate failed.")
    assert seriousness_line(report) == (
        "Findings total: 1 High. Security 1 + Reliability 0 + Architecture 0. Fails the release."
    )
    assert rank_label("HIGH", "kind-confirmed") == "High, fails the release"
    assert rank_label("MEDIUM", "kind-confirmed") == "Medium, does not fail the release"
    assert rank_label("HIGH", "kind-note") == (
        "High, model rank, does not fail the release"
    )


def test_model_note_is_visible_and_not_counted() -> None:
    measured = Issue(
        severity="MEDIUM",
        priority="P2",
        category="heuristic.mega_file",
        file="tests/test_deep.py",
        line=1,
        title="Mega-file",
        explanation="513 lines",
        recommendedFix="split",
        source="heuristic",
    )
    note = Issue(
        severity="HIGH",
        priority="P2",
        category="arch.readability_complexity",
        file="src/repolens/report.py",
        line=407,
        title="Function is overly complex",
        explanation="The model estimated a high score.",
        impact="harder to change",
        recommendedFix="split",
        codeExample="def smaller():\n    return 1\n",
        source="llm",
    )
    report = FindingReport(
        confidence=95,
        securityAuditConfidence=95,
        summary=Summary(),
        issues=[measured, note],
    )
    report.summary = report.recount_summary()
    md = render_markdown(report, mode="review", commit_go="go", push_go="go")
    _assert_note_counts(report, md)
    _assert_note_sections(md)
    _assert_note_brief(report, md)


def _assert_note_counts(report, md: str) -> None:
    assert report.summary.high == 0
    assert report.summary.medium == 1
    assert report.summary.low == 0
    assert "Function is overly complex" in md
    p2 = md.split("## Reliability", 1)[1].split("## Architecture", 1)[0]
    assert "def smaller():" in p2
    assert "_No findings in this band._" not in p2
    assert "## Review notes" not in md
    assert "· Review note (llm) ·" in p2
    assert "· Confirmed (heuristic) ·" in p2
    assert "Impact: harder to change" in md
    assert "def smaller():" in md


def _assert_note_sections(md: str) -> None:
    assert "| Area | Checks done | Findings | Model notes | Open questions | Next step |" in md
    assert "| Gate medium |" not in md
    assert (
        "| [Reliability](#p2-bugs-reliability-performance) | not run | 1 | 1 | 0 | "
        "Read the findings and the notes. They do not fail the release. |"
    ) in md
    assert "confirmed item ·" not in md
    assert "### Issues identified" not in md
    assert "### For leadership" in md
    assert "### For product" in md
    assert "### For architects" in md
    assert "### For developers" in md
    medium_rule = "Findings total: 1 Medium. Security 0 + Reliability 1 + Architecture 0."
    rule = (
        f"{medium_rule} Does not fail the release. Model rank: 1 High — does not fail the release."
    )
    assert rule in md
    assert md.count(medium_rule) == 1
    assert "Function is overly complex" not in md.split("## Reliability", 1)[0]
    verdict = "Gate passed — 0 blockers (1 confirmed item, 1 AI review note)."
    assert verdict in md
    assert md.index(verdict) < md.index("### For everyone")
    assert md.index("### For everyone") < md.index("## Reliability")


def _assert_note_brief(report, md: str) -> None:
    from repolens.report_brief_md import brief_payload

    payload = brief_payload(report)
    assert payload["forEveryone"] in md
    reliability = next(row for row in payload["forProduct"] if row["area"] == "Reliability")
    assert reliability["confirmed"] == 1
    assert reliability["reviewNotes"] == 1
    assert reliability["nextStep"] == (
        "Read the findings and the notes. They do not fail the release."
    )
    assert payload["forEveryone"].startswith("The release gate passed.")
    assert "Neither fails the release." in payload["forEveryone"]


def _listed_notes(count: int) -> list[Issue]:
    return [
        Issue(
            severity=Severity.LOW,
            priority="P2",
            category="rel.edge_cases",
            file=f"src/note_{index}.py",
            line=index + 1,
            title=f"Listed note {index}",
            explanation="A model note.",
            impact="harder to change",
            recommendedFix="Read it below.",
            source="llm",
        )
        for index in range(count)
    ]


def test_fewer_than_ten_issues_are_named_and_ten_are_counted() -> None:
    named = render_markdown(
        FindingReport(confidence=90, summary=Summary(), issues=_listed_notes(9)),
        mode="review",
        commit_go="n/a",
        push_go="n/a",
    )
    named_opening = named.split("## Reliability", 1)[0]
    assert "Gate passed — 0 blockers (0 confirmed items, 9 AI review notes)." in named_opening
    assert "| [Reliability](#p2-bugs-reliability-performance) | not run | 0 | 9 |" in named_opening
    named_rule = "Model rank: 9 Low — does not fail the release."
    assert named_rule in named_opening
    assert "Listed note 0" not in named_opening
    assert "Listed note 0" in named.split("## Reliability", 1)[1]

    counted_report = FindingReport(confidence=90, summary=Summary(), issues=_listed_notes(10))
    counted = render_markdown(counted_report, mode="review", commit_go="n/a", push_go="n/a")
    opening = counted.split("## Reliability", 1)[0]
    band = counted.split("## Reliability", 1)[1]
    counted_verdict = "Gate passed — 0 blockers (0 confirmed items, 10 AI review notes)."
    assert counted_verdict in opening
    assert "| [Reliability](#p2-bugs-reliability-performance) | not run | 0 | 10 |" in opening
    counted_rule = "Model rank: 10 Low — does not fail the release."
    assert counted_rule in opening
    assert opening.count(counted_rule) == 1
    assert opening.count(counted_verdict) == 1
    assert "Listed note 0" not in opening
    assert "Listed note 0" in band


def _between(markdown: str, start: str, end: str) -> str:
    return markdown.split(start, 1)[1].split(end, 1)[0].strip()


def _paragraph(markdown: str, heading: str) -> str:
    body = markdown.split(heading, 1)[1].lstrip("\n")
    return body.split("\n\n", 1)[0].strip()


def test_opening_states_the_clear_gate_once() -> None:
    """The clear-gate sentence stays in the leadership reading and nowhere else."""
    confirmed = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="rel.edge_cases",
        file="src/app.py",
        line=4,
        title="Retry drops the error",
        explanation="The retry path returns without the error.",
        recommendedFix="Return the error.",
        source="scanner",
    )
    note = Issue(
        severity=Severity.LOW,
        priority="P3",
        category="arch.kiss",
        file="src/app.py",
        line=20,
        title="Function is hard to follow",
        explanation="The model asked a person to read this.",
        recommendedFix="Split the function.",
        source="llm",
    )
    report = FindingReport(confidence=77, summary=Summary(), issues=[confirmed, note])
    report.summary = report.recount_summary()
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")

    clear = "Scanners and Fast Brain confirmed no critical or high item."
    assert clear not in markdown
    leadership = _between(markdown, "### For leadership", "### For product")
    assert leadership == (
        "Release gate passed (0 blockers). "
        "1 confirmed Medium item in Reliability and "
        "1 non-blocking AI review note in Architecture."
    )
    architects = _paragraph(markdown, "### For architects")
    developers = _paragraph(markdown, "### For developers")
    assert architects == (
        "No import graph and no complexity hotspots were measured on this run."
    )
    assert developers == (
        "1 confirmed item (app.py:4), which does not fail the release "
        "and 1 AI review note to skim. "
        "Start with [Plan to fix](#plan-to-fix)."
    )


def test_leadership_names_each_area_once() -> None:
    confirmed = [
        Issue(
            severity=Severity.MEDIUM,
            priority="P2",
            category="rel.edge_cases",
            file=f"src/rel_{index}.py",
            line=1,
            title=f"Reliability {index}",
            explanation="Measured.",
            recommendedFix="Fix it.",
            source="scanner",
        )
        for index in range(5)
    ]
    confirmed.extend(
        Issue(
            severity=Severity.LOW,
            priority="P3",
            category="arch.kiss",
            file=f"src/arch_{index}.py",
            line=1,
            title=f"Architecture {index}",
            explanation="Measured.",
            recommendedFix="Fix it.",
            source="heuristic",
        )
        for index in range(4)
    )
    report = FindingReport(confidence=75, summary=Summary(), issues=confirmed)
    report.summary = report.recount_summary()
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    leadership = _between(markdown, "### For leadership", "### For product")
    assert leadership == (
        "Release gate passed (0 blockers). "
        "5 confirmed Medium items in Reliability and "
        "4 confirmed Low items in Architecture, and no AI review notes."
    )
    assert "p2 reliability" not in leadership


def test_role_lines_name_this_run_and_match_json() -> None:
    confirmed = [
        Issue(
            severity=Severity.MEDIUM,
            priority="P2",
            category="heuristic.mega_file",
            file="src/repolens/report_html.py",
            line=1,
            title="Mega html",
            explanation="Long.",
            recommendedFix="Split it.",
            source="heuristic",
            fixTiming="before launch",
        ),
        Issue(
            severity=Severity.MEDIUM,
            priority="P2",
            category="heuristic.mega_file",
            file="tests/test_report_trust.py",
            line=1,
            title="Mega test",
            explanation="Long.",
            recommendedFix="Split it.",
            source="heuristic",
            fixTiming="before launch",
        ),
    ]
    notes = [
        Issue(
            severity=Severity.LOW,
            priority="P3",
            category="arch.kiss",
            file=f"src/note_{index}.py",
            line=1,
            title=f"Note {index}",
            explanation="A note.",
            recommendedFix="Read it.",
            source="llm",
        )
        for index in range(9)
    ]
    report = FindingReport(
        confidence=77,
        summary=Summary(),
        issues=confirmed + notes,
        graph=GraphBlock(
            status="ok",
            cycleCount=0,
            moduleCount=267,
            unreferencedModules=[f"repolens.mod{index}" for index in range(10)],
        ),
        complexity=ComplexityBlock(
            hotspots=[
                ComplexityHotspot(
                    file="src/repolens/report.py",
                    function="_append_source_files",
                    line=12,
                    cyclomatic=14,
                    cognitive=24,
                )
            ]
        ),
        whatBreaks={"callersWithoutTests": [f"src/changed_{index}.py" for index in range(9)]},
        coverage=CoverageBlock(
            covered=[f"sec.item{index}" for index in range(40)],
            missed=[f"rel.item{index}" for index in range(12)],
        ),
    )
    report.summary = report.recount_summary()
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    architects = (
        "0 import cycles across 267 modules, 10 unreferenced modules, and "
        "highest complexity hotspot `_append_source_files` (14/24). "
        "Start with [Module dependencies](#module-dependencies) and "
        "[Complexity](#complexity-fast-brain)."
    )
    developers = (
        "2 confirmed items (report_html.py:1, test_report_trust.py:1), "
        "which do not fail the release, "
        "9 changed files with callers and no importing tests, and "
        "9 AI review notes to skim. "
        "Start with [Plan to fix](#plan-to-fix) and [What breaks](#what-breaks)."
    )
    leadership = (
        "Release gate passed (0 blockers). "
        "2 confirmed Medium items in Reliability, "
        "9 non-blocking AI review notes in Architecture, and "
        "77% review completeness (40/52)."
    )
    assert _paragraph(markdown, "### For architects") == architects
    assert _paragraph(markdown, "### For developers") == developers
    assert _between(markdown, "### For leadership", "### For product") == leadership
    payload = brief_payload(report)
    assert "[#" not in str(payload["forArchitects"])
    assert "[#" not in str(payload["forDevelopers"])
    assert "Module dependencies" in str(payload["forArchitects"])
    assert "Plan to fix" in str(payload["forDevelopers"])
    assert payload["forLeadership"] == leadership
    html = render_full_report_html(report)
    assert 'href="#module-dependencies"' in html and 'href="#plan-to-fix"' in html
    assert 'id="gate-and-ai-audit"' not in html and "## Gate and AI audit" not in markdown
