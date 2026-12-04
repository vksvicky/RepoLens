"""Markdown / JSON report writers."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from repolens.disclaimer import disclaimer_markdown_lines
from repolens.report_blocks import markdown_blocks
from repolens.report_brief import brief_markdown, brief_payload, review_brief
from repolens.report_checklist import (
    _render_coverage_section,
    _render_durability_gaps_section,
    plan_to_fix_lines,
)
from repolens.report_metrics import (
    _render_audit_ledger,
    _render_metrics_section,
    format_collapsed_duplicates,
)
from repolens.report_sections import (
    _render_change_set_section,
    _render_complexity_section,
    _render_import_graph_section,
    _render_issue,
    _render_provenance_section,
    _render_quality_scorecard_section,
    _render_supply_chain_section,
    _render_suppressed_section,
    _render_testing_inventory_section,
    _render_verification_section,
)
from repolens.schema import FindingReport
from repolens.what_breaks import what_breaks_markdown

_FENCED_BLOCK_RE = re.compile(
    r"^\s*```[^\n]*\n(?P<body>.*?)\n```\s*$",
    re.DOTALL,
)

# Coverage N/A / missed notes travel in durabilityGaps for evaluation, but are not
# actionable "durability" todos — keep them out of the checkbox section.
_COVERAGE_TRANSPORT_GAP_RE = re.compile(
    r"^coverage:\S+\s*:\s*(N/A|missed)\b",
    re.IGNORECASE,
)

GATE_ADEQUACY_ONE_LINER = (
    "This is how much of the review checklist was answered, "
    "after a penalty for open severity. "
    "It is not a safety score and it is not a decision to commit or push."
)

GATE_CONFIDENCE_TABLE_NOTE = (
    "Gate confidence in the table is how complete this review was. "
    "It counts checklist answers and open severity. "
    "It is not a measure of how safe the project is."
)


def report_timestamp(when: datetime | None = None) -> datetime:
    """UTC clock used for report filenames and headings (all formats share this)."""
    if when is None:
        return datetime.now(UTC)
    if when.tzinfo is None:
        return when.replace(tzinfo=UTC)
    return when.astimezone(UTC)


def report_stamp(when: datetime | None = None) -> str:
    """Filesystem-safe UTC stamp: ``YYYY-MM-DD_HHMM`` (avoids same-day overwrites)."""
    return report_timestamp(when).strftime("%Y-%m-%d_%H%M")


def report_heading_time(when: datetime | None = None) -> str:
    """Human-readable UTC time for the report title: ``YYYY-MM-DD HH:MM UTC``."""
    return report_timestamp(when).strftime("%Y-%m-%d %H:%M UTC")


def format_duration(seconds: float | None) -> str | None:
    """Human-readable wall-clock duration for report headers."""
    if seconds is None:
        return None
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s ({total}s)"
    if minutes:
        return f"{minutes}m {secs}s ({total}s)"
    return f"{secs}s"


def format_two_lane_headline(report: FindingReport) -> str:
    """Punchy SecureVibes-style opener — provenance-honest."""
    prov = report.provenance
    fb = prov.fastBrainFiles if prov else None
    llm = prov.llmPackFiles if prov else None
    dur = format_duration(report.durationSeconds)
    parts: list[str] = []
    if fb is not None:
        fb_bit = f"Fast Brain: {fb} file(s)"
        if prov and prov.fastBrainSeconds is not None:
            fb_bit += f" in {prov.fastBrainSeconds:.1f}s"
        parts.append(fb_bit)
    if llm is not None:
        if prov and prov.llmBypassed:
            parts.append("Slow Brain: bypassed (triage clean)")
        else:
            sb_bit = f"Slow Brain: {llm} file(s)"
            if prov and prov.llmSeconds is not None:
                sb_bit += f" in {prov.llmSeconds:.1f}s"
            parts.append(sb_bit)
    if dur:
        parts.append(dur)
    parts.append(f"Release gate {review_brief(report).release_gate.lower()}")
    return " · ".join(parts)


def report_basename(mode: str, when: datetime | None = None) -> str:
    """Report stem including mode so sentinel/review/architecture do not collide.

    Example: ``gate_review_report_sentinel_2026-08-05_1430``
    """
    safe = mode.strip().lower().replace(" ", "_") or "review"
    return f"gate_review_report_{safe}_{report_stamp(when)}"


def write_markdown_report(
    report: FindingReport,
    out_dir: Path,
    *,
    mode: str = "review",
    commit_go: str = "n/a",
    push_go: str = "n/a",
    when: datetime | None = None,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report_basename(mode, when)}.md"
    path.write_text(
        render_markdown(
            report, mode=mode, commit_go=commit_go, push_go=push_go, when=when
        ),
        encoding="utf-8",
    )
    return path


def write_json_report(
    report: FindingReport,
    out_dir: Path,
    *,
    mode: str = "review",
    when: datetime | None = None,
) -> Path:
    import json

    from repolens.changeset import sync_diff_status

    sync_diff_status(report.issues)
    sync_diff_status(row.issue for row in report.suppressedIssues)
    report.summary = report.recount_summary()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report_basename(mode, when)}.json"
    payload = json.loads(report.model_dump_json())
    payload["brief"] = brief_payload(report)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _reviewed_project_name(report: FindingReport) -> str:
    prov = report.provenance
    if prov is None or not prov.reviewedPath:
        return ""
    return Path(prov.reviewedPath).name


def _reviewed_target_lines(report: FindingReport) -> list[str]:
    prov = report.provenance
    if prov is None or not prov.reviewedPath:
        return []
    from repolens.provenance_attest import source_value

    path = Path(prov.reviewedPath)
    lines = [
        f"**Project:** `{path.name}`",
        f"**Path:** `{path}`",
    ]
    place = source_value(prov)
    if place:
        lines.append(f"**Source:** `{place}`")
    if prov.repoLensVersion:
        lines.append(f"**RepoLens:** `{prov.repoLensVersion}`")
    return lines


def _deterministic_gate_line(report: FindingReport) -> str:
    blockers = report.summary.critical + report.summary.high
    state = "passed" if blockers == 0 else "failed"
    noun = "critical or high item" if blockers == 1 else "critical or high items"
    runs = list(report.scannerRuns or [])
    if runs:
        ran = sum(1 for run in runs if run.status == "ran")
        scope = f"{ran}/{len(runs)} scanners, {blockers} {noun}"
    else:
        scope = f"{blockers} {noun}"
    return f"**Deterministic gate:** {state} ({scope})."


def checklist_completeness(report: FindingReport) -> int | None:
    """Share of checklist items answered or out of scope, as a percent."""
    coverage = report.coverage
    if coverage is None:
        return None
    answered = len(coverage.covered)
    skipped = len(coverage.na)
    missed = len(coverage.missed)
    total = answered + skipped + missed
    if total == 0:
        return None
    return round(100 * (answered + skipped) / total)


def _checklist_coverage_line(report: FindingReport) -> str:
    detail = ""
    coverage = report.coverage
    completeness = checklist_completeness(report)
    if coverage is not None and completeness is not None:
        answered = len(coverage.covered)
        skipped = len(coverage.na)
        missed = len(coverage.missed)
        total = answered + skipped + missed
        done = answered + skipped
        detail = f" {done}/{total} answered or out of scope ({missed} not answered)."
        percent = completeness
        meaning = (
            "This is the share of checklist items answered or out of scope. "
            "It is not a safety score and it is not a decision to commit or push."
        )
    else:
        percent = report.confidence
        meaning = GATE_ADEQUACY_ONE_LINER
    return f"**Checklist coverage:** {percent}%.{detail} {meaning}"


def _markdown_heading(
    report: FindingReport,
    *,
    mode: str,
    commit_go: str,
    push_go: str,
    when: datetime | None,
) -> list[str]:
    heading_time = report_heading_time(when)
    project = _reviewed_project_name(report)
    title = f"{project} — {heading_time}" if project else heading_time
    lines = [
        f"# Gate review report — {title}",
        "",
        f"**Mode:** `{mode}`",
    ]
    lines.extend(_reviewed_target_lines(report))
    lines.append(f"**Generated:** {heading_time}")
    duration = format_duration(report.durationSeconds)
    if duration is not None:
        lines.append(f"**Duration:** {duration}")
    lines.append(_deterministic_gate_line(report))
    lines.append(_checklist_coverage_line(report))
    del commit_go, push_go
    headline = format_two_lane_headline(report)
    if headline:
        lines.extend(["", f"**Two-Lane:** {headline}", ""])
    return lines


def _llm_status_line(report: FindingReport) -> str | None:
    reused = getattr(report, "llmReusedFrom", None)
    if reused:
        return (
            f"- **LLM:** reused from last successful AI pass "
            f"(`{reused}`) — not a fresh deep review"
        )
    if getattr(report, "llmBypassed", False):
        return "- **LLM:** bypassed (scanners clean at triage floor)"
    if getattr(report, "llmSkipped", False):
        return (
            "- **LLM:** skipped (no fingerprint delta under `--changed` and "
            "no prior LLM snapshot to reuse)"
        )
    return None


def _markdown_verdict(report: FindingReport) -> list[str]:
    lines = [
        "",
        "## Gate verdict",
        "",
        *brief_markdown(report),
    ]
    collapsed = format_collapsed_duplicates(report)
    if collapsed is not None:
        lines.append(f"- **Same issue, counted once:** {collapsed}")
    status = _llm_status_line(report)
    if status is not None:
        lines.append(status)
    repairs = getattr(report, "llmRepairAttempts", None)
    if repairs:
        lines.append(
            f"- **LLM JSON repairs:** {repairs} micro-repair "
            "attempt(s) (hard cap 1 per pass)"
        )
    lines.append("")
    return lines


def _markdown_finding_fields() -> list[str]:
    return [
        "## Finding fields",
        "",
        "- **Priority:** Security (P1) · Reliability (P2) · Architecture (P3).",
        "- **Kind:** Confirmed, measured by a scanner or Fast Brain. "
        "Review note, written by the model until a person checks it.",
        "- **Fingerprint:** identity of the issue across runs — **prefer this** for "
        "`repolens explain` and for ignore / `feedback down`.",
        "- **Occurrence:** this appearance in *this* report only (also accepted by "
        "`explain`; changes every run).",
        "- **Source:** `scanner` · `heuristic` (Fast Brain) · `llm`.",
        "- **Location:** verified → SARIF-eligible; unverified → Markdown/JSON only.",
        "",
        "Full glossary: RepoLens `docs/faq.md` → *What do finding fields mean?*",
        "",
    ]


_BANDS = (
    (
        "P1",
        "P1 — Security",
        "securityAuditConfidence",
        "Security is what can fail the release gate. A confirmed item was measured "
        "by a scanner or Fast Brain. A review note was written by the model.",
    ),
    (
        "P2",
        "P2 — Bugs, reliability, performance",
        "reliabilityAuditConfidence",
        "Reliability is bugs, failures, and performance. On a review note, "
        "Critical, High, Medium, and Low are the model's ranking until a person checks it.",
    ),
    (
        "P3",
        "P3 — Architecture & quality",
        "architectureAuditConfidence",
        "Architecture is structure and quality. A long function or a similar Fast Brain "
        "measurement is a confirmed item.",
    ),
)


def _band_status(report: FindingReport, field: str, band_issues: list) -> str:
    if getattr(report, field) is not None:
        return ""
    if band_issues:
        return (
            " The model did not review this band on this run. "
            "Items below were measured by a scanner or Fast Brain."
        )
    return (
        " The model did not review this band on this run, and nothing was measured here. "
        "A single model pass reviews Security."
    )


def _markdown_priority_bands(report: FindingReport) -> list[str]:
    lines: list[str] = []
    for band, label, field, lead in _BANDS:
        band_issues = [issue for issue in report.issues if issue.priority == band]
        lines.extend([f"## {label}", "", lead + _band_status(report, field, band_issues), ""])
        if not band_issues:
            lines.extend(["_No findings in this band._", ""])
            continue
        for issue in band_issues:
            lines.extend(_render_issue(issue))
            lines.append("")
    return lines


def _markdown_model_notes(report: FindingReport) -> list[str]:
    """Notes are already written inside the priority bands. No second section."""
    del report
    return []


def _markdown_scanners(report: FindingReport) -> list[str]:
    lines = ["## Automated scanners", ""]
    if not report.scannerRuns:
        lines.extend(["_No scanners requested or configured._", ""])
        return lines
    for run in report.scannerRuns:
        detail = f" — {run.detail}" if run.detail else ""
        count = f" ({run.findingCount} finding(s))" if run.status == "ran" else ""
        lines.append(f"- **{run.tool}**: `{run.status}`{detail}{count}")
    from repolens.report_blocks import format_scanner_times

    times = format_scanner_times(report.scannerRuns)
    if times:
        lines.append("")
        lines.append(times)
    lines.append("")
    return lines


def _markdown_plan(report: FindingReport) -> list[str]:
    return [
        "## Plan to fix",
        "",
        "Work to do next. Quick wins are marked fix now. Structural rows are shape "
        "problems, such as a file that is too large. Complexity rows are functions "
        "Fast Brain measured above its threshold.",
        "",
        *plan_to_fix_lines(report),
    ]


def _markdown_scores(report: FindingReport) -> list[str]:
    if report.scores is None:
        return []
    score = report.scores
    return [
        "## Architecture scores",
        "",
        "| Dimension | Score (1–10) |",
        "|-----------|--------------|",
        f"| Architecture | {score.architecture} |",
        f"| Security | {score.security} |",
        f"| Maintainability | {score.maintainability} |",
        f"| Performance | {score.performance} |",
        f"| Scalability | {score.scalability} |",
        f"| Production readiness | {score.productionReadiness} |",
        "",
    ]


def render_markdown(
    report: FindingReport,
    *,
    mode: str,
    commit_go: str,
    push_go: str,
    when: datetime | None = None,
) -> str:
    lines = _markdown_heading(
        report, mode=mode, commit_go=commit_go, push_go=push_go, when=when
    )
    lines.extend(_markdown_verdict(report))
    lines.extend(what_breaks_markdown(report))
    lines.extend(markdown_blocks(report))
    lines.extend(_render_metrics_section(report))
    lines.extend(_markdown_finding_fields())
    lines.extend(_markdown_priority_bands(report))
    lines.extend(_markdown_model_notes(report))
    lines.extend(_markdown_scanners(report))
    lines.extend(_render_quality_scorecard_section(report))
    lines.extend(_render_complexity_section(report))
    lines.extend(_render_testing_inventory_section(report))
    lines.extend(_render_supply_chain_section(report))
    lines.extend(_render_change_set_section(report))
    lines.extend(_render_import_graph_section(report))
    lines.extend(_render_provenance_section(report))
    lines.extend(_render_verification_section(report))
    lines.extend(_render_suppressed_section(report))
    lines.extend(_markdown_plan(report))
    lines.extend(_render_durability_gaps_section(report))
    lines.extend(_render_coverage_section(report))
    lines.extend(_markdown_scores(report))
    lines.extend(_render_audit_ledger(report))
    lines.extend(disclaimer_markdown_lines())
    return "\n".join(lines)


def is_coverage_transport_gap(gap: str) -> bool:
    """True when a gap is a coverage N/A or missed note (not a real durability todo)."""
    return bool(_COVERAGE_TRANSPORT_GAP_RE.match(gap.strip()))




def render_code_example_fenced(code_example: str) -> list[str]:
    """Return Markdown lines for a code example without nested fence breakage.

    LLMs often return examples already wrapped in `` ```lang … ``` ``. Wrapping
    those again with `` ``` `` breaks CommonMark. Strip a single outer fence,
    then wrap with a fence longer than any run of backticks in the body.
    """
    text = code_example.strip("\n")
    match = _FENCED_BLOCK_RE.match(text)
    if match:
        body = match.group("body").rstrip("\n")
    else:
        body = text.rstrip("\n")
        # Defensive: drop a lone leading/trailing fence line if present.
        lines = body.splitlines()
        if lines and lines[0].lstrip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        body = "\n".join(lines).rstrip("\n")

    longest = 0
    for line in body.splitlines():
        run = 0
        for ch in line:
            if ch == "`":
                run += 1
                longest = max(longest, run)
            else:
                run = 0
    fence = "`" * max(3, longest + 1)
    return [fence, body, fence] if body else [fence, fence]

