"""The Markdown and HTML report count checks done per band, like the terminal."""

from __future__ import annotations

from repolens.executive_summary import render_executive_summary_md
from repolens.report import render_markdown
from repolens.report_blocks import ai_audit_lines, ai_audit_sentence
from repolens.report_brief import review_brief
from repolens.schema import CoverageBlock, FindingReport, Summary

_HEADER = "| Area | Checks done | Findings | Model notes | Open questions | Next step |"


def _coverage() -> CoverageBlock:
    return CoverageBlock(
        covered=["sec.secrets", "sec.injection", "rel.edge_cases", "arch.testing"],
        na={"sec.xxe": "No XML parsing.", "arch.pwa": "No service worker."},
        missed=["sec.ssrf", "arch.dry", "arch.kiss", "arch.api"],
    )


def _report(**overrides: object) -> FindingReport:
    base: dict[str, object] = {
        "confidence": 0,
        "summary": Summary(),
        "securityAuditConfidence": 81,
        "reliabilityAuditConfidence": 91,
        "architectureAuditConfidence": 0,
        "coverage": _coverage(),
    }
    base.update(overrides)
    return FindingReport(**base)  # type: ignore[arg-type]


def _md(report: FindingReport) -> str:
    return render_markdown(report, mode="review", commit_go="go", push_go="go")


# --- Right ----------------------------------------------------------------------------


def test_the_ai_line_counts_checks_instead_of_a_penalty_percent() -> None:
    sentence = ai_audit_sentence(_report())

    assert sentence == (
        "AI deep audit: 6/10 checks done — Security 3/4 · Reliability 1/1 · Architecture 2/5."
    )


def test_the_markdown_and_html_no_longer_lead_with_architecture_zero() -> None:
    from repolens.report_html import render_full_report_html

    md = _md(_report())
    html = render_full_report_html(_report(), markdown=md)

    for text in (md, html):
        assert "Architecture 2/5" in text
        assert "AI deep audit: 0%" not in text


def test_the_area_table_has_a_checks_done_column() -> None:
    md = _md(_report())

    assert _HEADER in md
    assert "| [Architecture](#p3-architecture-quality) | 2/5 | 0 | 0 | 3 |" in md
    assert "| [Security](#p1-security) | 3/4 | 0 | 0 | 1 |" in md


def test_the_executive_summary_table_matches() -> None:
    text = render_executive_summary_md(_report())

    assert _HEADER in text
    assert "| Architecture | 2/5 | 0 | 0 | 3 |" in text


# --- Boundary -------------------------------------------------------------------------


def test_a_band_that_did_not_run_says_not_run() -> None:
    report = _report(architectureAuditConfidence=None)

    assert "Architecture not run" in ai_audit_lines(report)[1]
    assert "| [Architecture](#p3-architecture-quality) | not run |" in _md(report)
    assert ai_audit_lines(report)[0] == "AI DEEP AUDIT: 4/5 checks done"


def test_a_band_with_no_checklist_ids_keeps_its_percent() -> None:
    coverage = CoverageBlock(covered=["sec.secrets"], missed=["arch.dry"])
    report = _report(coverage=coverage)

    assert "Reliability 91%" in ai_audit_lines(report)[1]
    assert "| [Reliability](#p2-bugs-reliability-performance) | — |" in _md(report)


def test_without_coverage_the_line_keeps_percentages() -> None:
    report = _report(coverage=None)

    assert ai_audit_sentence(report) == (
        "AI deep audit: 0% — Security 81% · Reliability 91% · Architecture 0%."
    )


def test_an_incomplete_audit_still_says_incomplete() -> None:
    report = _report(auditIncomplete=True, architectureAuditConfidence=None)

    assert ai_audit_lines(report)[0] == "AI DEEP AUDIT: INCOMPLETE"


def test_an_id_listed_twice_counts_once() -> None:
    coverage = CoverageBlock(covered=["arch.dry"], na={"arch.dry": "dup"}, missed=["arch.kiss"])
    report = _report(coverage=coverage)

    assert "Architecture 1/2" in ai_audit_lines(report)[1]


# --- Cross-check: terminal, Markdown, and brief agree ---------------------------------


def test_terminal_and_markdown_count_the_same_checks() -> None:
    from repolens.cli.export import _work_line

    report = _report()
    rows = review_brief(report).for_product
    architecture = next(row for row in rows if row.area == "Architecture")

    assert _work_line(architecture, report).startswith("2/5 checks done")
    assert "Architecture 2/5" in _md(report)
