"""The HTML page points at the four reading acts and marks the two card kinds."""

from __future__ import annotations

from repolens.report_html import render_full_report_html
from repolens.schema import FindingReport, Issue, ScannerRun, Severity, Summary


def _issue(source: str, title: str) -> Issue:
    return Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="rel.edge_cases",
        file="src/app.py",
        line=4,
        title=title,
        explanation="The return is unchecked.",
        impact="",
        recommendedFix="Check it.",
        codeExample="",
        source=source,  # type: ignore[arg-type]
    )


def test_flow_bar_links_the_acts_and_cards_mark_kind() -> None:
    report = FindingReport(
        confidence=40,
        summary=Summary(),
        issues=[_issue("scanner", "Unchecked return"), _issue("llm", "Model note")],
        scannerRuns=[ScannerRun(tool="gitleaks", status="ran")],
    )
    html = render_full_report_html(report)
    assert '<nav id="flow" class="acts">' in html
    assert 'href="#gate-verdict"' in html
    assert 'href="#p1-security"' in html or 'href="#what-breaks"' in html
    assert 'href="#automated-scanners"' in html
    assert "Review questions" in html
    assert "kind-confirmed" in html
    assert "kind-note" in html
    assert "dashed" in html
    assert 'class="flow"' in html


def test_flow_bar_omits_an_act_whose_target_is_missing() -> None:
    report = FindingReport(confidence=40, summary=Summary())
    markdown = "\n".join(
        [
            "# Gate review",
            "",
            "## Gate verdict",
            "",
            "The gate passed.",
            "",
            "## Security",
            "",
            "_No findings in this band._",
        ]
    )
    html = render_full_report_html(report, markdown=markdown)
    assert 'href="#gate-verdict"' in html
    assert 'href="#p1-security"' in html
    assert "Health &amp; Scanners" not in html
    assert "Review questions" not in html
