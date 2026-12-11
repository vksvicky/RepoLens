"""One sample report must say the same thing in JSON, Markdown, and HTML."""

from __future__ import annotations

import json
import re
from pathlib import Path

from repolens.issue_ids import stable_id
from repolens.report import render_markdown, write_json_report
from repolens.report_html import _H2_IDS, render_full_report_html
from repolens.schema import (
    ChangeSetBlock,
    CoverageBlock,
    FindingReport,
    GraphBlock,
    Issue,
    ScannerRun,
    Severity,
    Summary,
)

_H2 = re.compile(r"^## (.+)$", re.MULTILINE)
_HTML_H2 = re.compile(r"<h2(?: id=\"([^\"]*)\")?>(.*?)</h2>")
_HREF = re.compile(r'href="#([^"]+)"')
_ID = re.compile(r'id="([^"]+)"')
_MD_FP = re.compile(
    r"^`[^`]+` · (?:Review note|Confirmed) \([^)]+\) · \S+ · `([^`]+)`",
    re.MULTILINE,
)
_HTML_FP = re.compile(
    r"<code>[^<]+</code> · (?:Review note|Confirmed) \([^)]+\) · \S+ · <code>([^<]+)</code>"
)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _issue(
    *,
    priority: str,
    severity: Severity,
    category: str,
    title: str,
    source: str,
) -> Issue:
    return Issue(
        severity=severity,
        priority=priority,  # type: ignore[arg-type]
        category=category,
        file="src/app.py",
        line=12,
        title=title,
        explanation=f"{title} is recorded in the report.",
        impact="A reader can miss it." if severity == Severity.HIGH else "",
        recommendedFix="Change the code.",
        codeExample="x = 1\n" if severity == Severity.HIGH else "",
        source=source,  # type: ignore[arg-type]
        diffStatus="new",
        stableId=stable_id(category=category, file="src/app.py", title=title),
    )


def _sample() -> FindingReport:
    covered = [f"sec.item{index}" for index in range(30)]
    skipped = {f"rel.item{index}": "out of scope" for index in range(10)}
    missed = [f"arch.item{index}" for index in range(12)]
    return FindingReport(
        confidence=49,
        summary=Summary(),
        issues=[
            _issue(
                priority="P1",
                severity=Severity.LOW,
                category="sec.injection",
                title="Review the query",
                source="llm",
            ),
            _issue(
                priority="P2",
                severity=Severity.MEDIUM,
                category="rel.edge_cases",
                title="Retry can drop an error",
                source="scanner",
            ),
            _issue(
                priority="P3",
                severity=Severity.LOW,
                category="arch.kiss",
                title="Function is hard to follow",
                source="heuristic",
            ),
        ],
        coverage=CoverageBlock(covered=covered, na=skipped, missed=missed),
        securityAuditConfidence=100,
        reliabilityAuditConfidence=79,
        architectureAuditConfidence=49,
        scoreNotes=["Architecture is the lowest band."],
        scannerRuns=[ScannerRun(tool="semgrep", status="ran")],
        changeSet=ChangeSetBlock(base="main", pathCount=1, paths=["src/app.py"]),
        graph=GraphBlock(status="ok", moduleCount=2, packageCount=1),
    )


def _markdown_headings(markdown: str) -> list[str]:
    headings: list[str] = []
    for match in _H2.finditer(markdown):
        label = match.group(1).strip()
        headings.append(_H2_IDS.get(label, _slug(label)))
    return headings


def _html_headings(page: str) -> list[str]:
    headings: list[str] = []
    for match in _HTML_H2.finditer(page):
        slug = match.group(1) or _slug(re.sub(r"<[^>]+>", "", match.group(2)))
        headings.append(slug)
    return headings


def test_json_markdown_and_html_carry_the_same_report(tmp_path: Path) -> None:
    report = _sample()
    payload = json.loads(write_json_report(report, tmp_path).read_text(encoding="utf-8"))
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    page = render_full_report_html(report)

    fingerprints = [issue["stableId"] for issue in payload["issues"]]
    assert fingerprints == _MD_FP.findall(markdown)
    assert fingerprints == _HTML_FP.findall(page)
    assert len(fingerprints) == len(set(fingerprints))

    assert _markdown_headings(markdown) == _html_headings(page)

    summary = payload["summary"]
    assert summary["confirmed"] + summary["reviewNotes"] == len(payload["issues"])

    ids = set(_ID.findall(page))
    broken = [href for href in _HREF.findall(page) if href not in ids]
    assert broken == []
    assert "why-a-score-is-low" in ids
    assert "#why-a-score-is-low" in page
