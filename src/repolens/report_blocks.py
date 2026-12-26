"""Two visual blocks: the deterministic gate versus the AI deep audit.

Shared by the Markdown report and the CLI summary so both read the same way.
The gate depends only on scanners and Fast Brain; the AI audit is a separate
signal and is never blended into the gate verdict.
"""

from __future__ import annotations

from repolens.schema import FindingReport, ScannerRun

_BANDS = (
    ("Security", "securityAuditConfidence", "p1"),
    ("Reliability", "reliabilityAuditConfidence", "p2"),
    ("Architecture", "architectureAuditConfidence", "p3"),
)


def deterministic_gate_passes(report: FindingReport) -> bool:
    """True when no Critical or High finding is open.

    Scanner failed status alone does not flip FAIL.
    """
    return report.summary.critical + report.summary.high == 0


def format_scanner_times(runs: list[ScannerRun]) -> str | None:
    """One line of tools that ran. A skip or failure contributes no number."""
    parts = [
        f"{run.tool} {run.durationSeconds:.1f}s"
        for run in runs
        if run.durationSeconds is not None
    ]
    if not parts:
        return None
    return "Scanners: " + " · ".join(parts)


def _scanner_ratio(report: FindingReport) -> str | None:
    runs = report.scannerRuns
    if not runs:
        return None
    ran = sum(1 for run in runs if run.status == "ran")
    return f"Scanners: {ran}/{len(runs)}"


def deterministic_gate_lines(report: FindingReport) -> list[str]:
    """Heading plus one detail line for the scanner and Fast Brain gate."""
    high_count = report.summary.critical + report.summary.high
    if deterministic_gate_passes(report):
        verdict = "Scanner gate: no critical or high"
    else:
        verdict = f"Scanner gate: {high_count} critical or high"
    parts: list[str] = []
    ratio = _scanner_ratio(report)
    if ratio is not None:
        parts.append(ratio)
    parts.append(f"Fast Brain Critical/High {high_count}")
    return [verdict, "  " + " · ".join(parts)]


def _kept_pass(report: FindingReport, role: str) -> bool:
    for gap in report.durabilityGaps:
        text = gap.lower()
        if "finished passes are kept:" not in text and "passes that finished" not in text:
            continue
        if role in text:
            return True
    return False


def _band_label(report: FindingReport, name: str, attr: str, role: str) -> str:
    from repolens.report_brief import band_checks

    value = getattr(report, attr)
    if value is not None:
        answered, total = band_checks(report, name)
        return f"{name} {answered}/{total}" if total else f"{name} {value}%"
    if _kept_pass(report, role):
        return f"{name} finished"
    if report.auditIncomplete:
        if any("aborted by user" in gap.lower() for gap in report.durabilityGaps):
            return f"{name} did not finish"
        return f"{name} UNVERIFIED"
    return f"{name} not run"


def _headline_value(report: FindingReport) -> str:
    if report.auditIncomplete:
        return "INCOMPLETE"
    from repolens.report_brief import band_checks

    scored = [
        (name, getattr(report, attr))
        for name, attr, _ in _BANDS
        if getattr(report, attr) is not None
    ]
    if not scored:
        return "NOT RUN"
    counts = [band_checks(report, name) for name, _value in scored]
    total = sum(band_total for _answered, band_total in counts)
    if total:
        answered = sum(band_answered for band_answered, _total in counts)
        return f"{answered}/{total} checks done"
    return f"{min(value for _name, value in scored)}%"


def ai_audit_lines(report: FindingReport) -> list[str]:
    """Heading plus per-band detail; INCOMPLETE and UNVERIFIED when incomplete."""
    labels = [_band_label(report, name, attr, role) for name, attr, role in _BANDS]
    return [f"AI DEEP AUDIT: {_headline_value(report)}", "  " + " · ".join(labels)]


def ai_audit_sentence(report: FindingReport) -> str:
    """The one AI line that is not already in the gate header."""
    headline, detail = ai_audit_lines(report)
    value = headline.removeprefix("AI DEEP AUDIT: ").strip()
    shown = {"NOT RUN": "not run", "INCOMPLETE": "incomplete"}.get(value, value)
    return f"AI deep audit: {shown} — {detail.strip()}."


def markdown_blocks(report: FindingReport) -> list[str]:
    """The AI audit line. It sits under Gate verdict. The scanner gate is not repeated."""
    return [
        ai_audit_sentence(report),
        "",
        "_The gate uses scanners and Fast Brain only. The AI audit is scored "
        "separately and never changes the gate verdict._",
        "",
    ]
