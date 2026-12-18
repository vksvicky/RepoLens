"""Section order and Plan to fix groups."""

from __future__ import annotations

import json

from repolens.report import render_markdown, write_json_report
from repolens.schema import (
    CoverageBlock,
    FindingReport,
    Issue,
    ProvenanceBlock,
    ScannerRun,
    Summary,
    SupplyChainBlock,
)


def _issue(**kwargs: object) -> Issue:
    fields: dict[str, object] = {
        "severity": "MEDIUM",
        "priority": "P2",
        "category": "heuristic.mega_file",
        "file": "src/app.py",
        "line": 1,
        "title": "Mega file",
        "explanation": "The file is long.",
        "recommendedFix": "Split it.",
        "source": "heuristic",
        "fixTiming": "before launch",
    }
    fields.update(kwargs)
    return Issue(**fields)


def _with_timing(issue: Issue, timing: object) -> Issue:
    data = issue.model_dump()
    data["fixTiming"] = timing
    return Issue.model_construct(**data)


def _render(report: FindingReport) -> str:
    return render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")


def test_sections_follow_the_four_acts() -> None:
    report = FindingReport(
        confidence=40,
        summary=Summary(medium=1),
        securityAuditConfidence=80,
        issues=[_issue(title="Mega file", priority="P2")],
        whatBreaks={"callers": [], "missingCompanions": [], "tests": []},
        scannerRuns=[ScannerRun(tool="gitleaks", status="ran", findingCount=0)],
        supplyChain=SupplyChainBlock(),
        coverage=CoverageBlock(missed=["rel.error_recovery"]),
        provenance=ProvenanceBlock(repoLensVersion="1.3.1"),
    )
    text = _render(report)
    headings = [line.removeprefix("## ") for line in text.splitlines() if line.startswith("## ")]
    assert headings.index("Plan to fix") < headings.index("What breaks")
    assert headings.index("What breaks") < headings.index("Reliability")
    assert headings.index("Automated scanners") < headings.index("Supply chain")
    assert headings.index("Review questions") < headings.index("Metrics")
    assert headings.index("Provenance") < headings.index("Finding fields")
    assert "**Confirmed**" in text
    assert "### Reliability · Medium · Mega file" in text
    assert "### Confirmed" not in text


def test_plan_groups_confirmed_work_by_timing(tmp_path) -> None:
    note = _issue(
        title="No concurrency issues detected in app.py",
        source="llm",
        fixTiming="immediately",
        priority="P3",
        category="rel.concurrency",
    )
    soon = _issue(title="Split the mega file", fixTiming="before launch")
    later = _issue(
        title="Name the magic number",
        fixTiming="if time permits",
        category="heuristic.magic_number",
    )
    report = FindingReport(
        confidence=40,
        summary=Summary(medium=2),
        issues=[note, soon, later],
        whatBreaks={"callers": [], "missingCompanions": [], "tests": []},
    )
    text = _render(report)
    plan = text.split("## Plan to fix", 1)[1].split("## What breaks", 1)[0]
    assert "### Fix before launch" not in plan
    assert "Split the mega file" in plan
    assert "### If time permits" in plan
    assert "Name the magic number" in plan
    assert "No concurrency issues detected" not in plan
    assert "Quick wins:" not in plan
    assert plan.index("Split the mega file") < plan.index("Name the magic number")
    payload = json.loads(write_json_report(report, tmp_path).read_text(encoding="utf-8"))
    assert payload["schemaVersion"] == "1.0"
    assert {issue["priority"] for issue in payload["issues"]} <= {"P1", "P2", "P3"}


def test_medium_timing_does_not_read_as_a_launch_block() -> None:
    medium = _issue(title="Split the mega file", fixTiming="before launch")
    high = _issue(
        title="Open redirect",
        severity="HIGH",
        priority="P1",
        category="sec.example",
        fixTiming="before launch",
        impact="A user can be sent off site.",
        codeExample="return redirect(url)\n",
    )
    report = FindingReport(
        confidence=40,
        summary=Summary(high=1, medium=1),
        issues=[medium, high],
    )
    text = _render(report)
    plan = text.split("## Plan to fix", 1)[1].split("\n## ", 1)[0]
    before = plan.split("### Fix before launch", 1)[1].split("### If time permits", 1)[0]
    later = plan.split("### If time permits", 1)[1]
    assert "Open redirect" in before
    assert "Split the mega file" not in before
    assert "Split the mega file" in later
    assert "Only a confirmed Critical or High fails the release." in plan
    assert "A confirmed Medium or Low does not." in plan


def test_bad_fix_timing_still_lands_in_a_group() -> None:
    critical = _with_timing(
        _issue(
            severity="CRITICAL",
            priority="P1",
            category="imported",
            title="Imported critical",
            source="scanner",
            impact="A critical hole.",
            codeExample="pass",
        ),
        None,
    )
    low = _with_timing(
        _issue(
            severity="LOW",
            priority="P3",
            category="imported",
            title="Imported low",
            source="scanner",
        ),
        "soon",
    )
    report = FindingReport(
        confidence=40,
        summary=Summary(critical=1, low=1),
        issues=[critical, low],
    )
    text = _render(report)
    before = text.split("### Fix before launch", 1)[1].split("### If time permits", 1)[0]
    later = text.split("### If time permits", 1)[1]
    assert "Imported critical" in before
    assert "Imported low" in later
