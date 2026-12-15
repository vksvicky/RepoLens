"""Markdown metrics table for a gate report."""

from __future__ import annotations

from repolens.schema import FindingReport, Severity

_GATE_SEVERITIES = {Severity.CRITICAL, Severity.HIGH}

_AREA_PREFIX = {
    "Security": "sec.",
    "Reliability": "rel.",
    "Architecture": "arch.",
}


def _open_titles(report: FindingReport, area: str) -> list[str]:
    prefix = _AREA_PREFIX.get(area)
    coverage = report.coverage
    if prefix is None or coverage is None:
        return []
    from repolens.coverage import checklist_title

    return [checklist_title(cid) for cid in coverage.missed if cid.startswith(prefix)]


def open_question_count_clause(report: FindingReport, area: str) -> str:
    """How many open questions lowered this band, without repeating their names."""
    titles = _open_titles(report, area)
    if not titles:
        return ""
    count = len(titles)
    noun = "question" if count == 1 else "questions"
    verb = "lowers" if count == 1 else "lower"
    return f"{count} open {noun} {verb} this score"


def open_question_clause(report: FindingReport, area: str) -> str:
    """The open questions that lowered this band, named for the written report."""
    brief = open_question_count_clause(report, area)
    titles = _open_titles(report, area)
    if not brief:
        return ""
    return f"{brief}: {', '.join(titles)}"


def format_collapsed_duplicates(report: FindingReport) -> str | None:
    """Extra scanner reports of an issue already in Critical and High.

    Model notes stay in the report and are not described as dropped.
    Ignored findings stay on the Suppressed row. ``None`` when nothing was
    repeated.
    """
    unique = report.summary.critical + report.summary.high
    # Nothing in Critical and High means nothing was counted above.
    if unique == 0:
        return None
    raw = report.rawCriticalHighCount
    if raw is None or raw <= unique:
        return None
    suppressed = sum(
        1
        for row in report.suppressedIssues
        if row.issue.severity in _GATE_SEVERITIES
    )
    notes = sum(
        1
        for issue in report.issues
        if issue.source == "llm" and issue.severity in _GATE_SEVERITIES
    )
    extra = raw - unique - suppressed - notes
    if extra <= 0:
        return None
    if extra == 1:
        return "1 extra report of an issue already counted above"
    return f"{extra} extra reports of issues already counted above"


def suppression_suffix(report: FindingReport) -> str:
    """How the suppressed rows were recorded, or empty when there are none."""
    rows = report.suppressedIssues
    if not rows:
        return ""
    if all(row.mechanism == "ignore_file" for row in rows):
        return " (via .repolens-ignore)"
    if all(row.mechanism == "disable_comment" for row in rows):
        return " (via inline disable comments)"
    return " (via .repolens-ignore or inline disable comments)"


def _clock(seconds: float | None) -> str:
    """Hours, minutes, and seconds. The raw second total stays in the JSON field."""
    from repolens.report import format_duration

    text = format_duration(seconds)
    if text is None:
        return ""
    return text.split(" (", 1)[0]


def _metrics_severity_rows(report: FindingReport) -> list[str]:
    rows: list[str] = []
    if report.suppressedIssues:
        rows.append(
            f"| Suppressed | {len(report.suppressedIssues)} | "
            f"Reviewed and excluded from the gate{suppression_suffix(report)} |"
        )
    if report.durationSeconds is not None:
        rows.append(
            f"| Duration | {_clock(report.durationSeconds)} | Wall-clock time for "
            "this review |"
        )
    return rows


def _metrics_provenance_rows(report: FindingReport) -> list[str]:
    prov = report.provenance
    if prov is None or prov.fastBrainFiles is None:
        return []
    rows = [
        f"| Fast Brain files | {prov.fastBrainFiles} | Inventory used for "
        "whole-tree heuristics (Phase 6.11 Two-Lane) |"
    ]
    if prov.llmPackFiles is not None:
        rows.append(
            f"| LLM pack files | {prov.llmPackFiles} | Files sent to the model, "
            "capped at 200 by default, not the whole tree. "
            "0 if bypassed or scanners-only |"
        )
    if prov.fastBrainSeconds is not None:
        from repolens.pipeline.pass_timing import activity_clock

        rows.append(
            f"| Fast Brain time | {activity_clock(prov.fastBrainSeconds)} | Wall time "
            "for whole-tree heuristics |"
        )
    if prov.llmSeconds is not None:
        rows.append(
            f"| Slow Brain time | {_clock(prov.llmSeconds)} | Wall time for "
            "LLM / deep analysis. The pass rows below are the split. |"
        )
    from repolens.pipeline.pass_timing import activity_time_rows

    for label, value in activity_time_rows(report):
        if label == "Fast Brain time":
            continue
        rows.append(
            f"| {label} | {value} | This activity on its own. "
            "Do not add it into another row. |"
        )
    return rows


def _why_link(reasons: list[str]) -> str:
    if not reasons:
        return ""
    return " [Why](#why-a-score-is-low)"


def _band_meaning(report: FindingReport, area: str, plain: str) -> str:
    clause = open_question_clause(report, area)
    if not clause:
        return plain
    return f"{clause}. A confirmed Medium or Low does not."


def _metrics_band_rows(report: FindingReport, reasons: list[str]) -> list[str]:
    rows: list[str] = []
    why = _why_link(reasons)
    bands = (
        (
            "Security",
            report.securityAuditConfidence,
            "Security checklist plus Critical/High security findings.",
        ),
        (
            "Reliability",
            report.reliabilityAuditConfidence,
            "Reliability checklist plus Critical/High reliability findings.",
        ),
        (
            "Architecture",
            report.architectureAuditConfidence,
            "Architecture checklist plus Critical/High architecture findings.",
        ),
    )
    for area, score, plain in bands:
        if score is None:
            continue
        meaning = _band_meaning(report, area, plain)
        rows.append(f"| {area} audit confidence | {score}% | {meaning}{why} |")
    collapsed = format_collapsed_duplicates(report)
    if collapsed is not None:
        rows.append(
            f"| Same issue, counted once | {collapsed} | Extra scanner reports of an "
            "issue already included in Critical and High. Model notes are not "
            "included. |"
        )
    return rows


def _metrics_why_low_section(reasons: list[str]) -> list[str]:
    lines = [
        (
            "| Review questions | (below) | [Review questions](#review-questions): answered, "
            "does not apply, or not answered |"
        ),
        "",
        "### How these % are calculated",
        "",
        "- **Gate** is the lowest band. Each open question in a band lowers that "
        "band by 4 points, and the band row names those questions.",
        "- **Security, reliability, and architecture** also drop for a confirmed "
        "Critical or High in that band.",
        "- Medium and Low findings do not change these percentages.",
        "- Each unanswered question is explained under [Review questions](#review-questions).",
        "- Full arithmetic: RepoLens `docs/faq.md` → *What do report metrics mean?*",
        "",
    ]
    if reasons:
        lines.extend(
            [
                "### Why a score is low",
                "",
                "Shown when a band or the gate is under 70%. Medium and Low findings "
                "do not change these percentages. Each unanswered question is "
                "explained under [Review questions](#review-questions).",
                "",
            ]
        )
        lines.extend(f"- {reason}" for reason in reasons)
        lines.append("")
    return lines


def _render_metrics_section(report: FindingReport) -> list[str]:
    """Glossary + band audit confidences (Phase 5.1) + Two-Lane counts (6.11)."""
    has_bands = (
        report.securityAuditConfidence is not None
        or report.architectureAuditConfidence is not None
        or report.reliabilityAuditConfidence is not None
    )
    prov = report.provenance
    has_fast_brain = prov is not None and prov.fastBrainFiles is not None
    if not has_bands and not has_fast_brain:
        return []
    reasons: list[str] = []
    if has_bands:
        from repolens.metrics import low_audit_explanations

        reasons = list(report.scoreNotes) or low_audit_explanations(report)
    lines = [
        "## Metrics",
        "",
        (
            "**Gate confidence** is the lowest band score. "
            "Each band already drops for its own unanswered checklist items "
            "and for a critical or high finding in that band. "
            "It is not a safety score and it is not a decision to commit or push. "
            "Band audits score checklist honesty "
            "per P1/`sec.*`, P2/`rel.*`, and P3/`arch.*`."
        ),
        "",
        "| Metric | Value | Meaning |",
        "|--------|-------|---------|",
        (
            f"| Gate confidence | {report.confidence}% | Lowest band. "
            "A missed checklist id lowers that band once. "
            + (
                "[Why](#why-a-score-is-low) · [Review questions](#review-questions) |"
                if reasons
                else "[Review questions](#review-questions) |"
            )
        ),
    ]
    lines.extend(_metrics_severity_rows(report))
    lines.extend(_metrics_provenance_rows(report))
    lines.extend(_metrics_band_rows(report, reasons))
    if has_bands:
        lines.extend(_metrics_why_low_section(reasons))
    else:
        lines.append("")
    return lines


_CLOUD_PROVIDERS = frozenset(
    {"openai", "anthropic", "gemini", "vertex", "bedrock", "deepseek"}
)


def _data_boundary(provider: str | None) -> str:
    name = (provider or "").strip().lower()
    if name == "ollama":
        return (
            "Local model. Source text was not sent to a cloud model API. "
            "Scanner tools may still contact their own services."
        )
    if name in _CLOUD_PROVIDERS:
        return (
            f"Model calls used `{provider}`. This run was not air-gapped. "
            "Scanner tools may still contact their own services."
        )
    if name == "openai_compatible":
        return (
            "Model calls used the configured OpenAI-compatible endpoint. "
            "Treat this as air-gapped only when that endpoint is on this machine."
        )
    if name:
        return (
            f"Model calls used `{provider}`. "
            "Confirm that endpoint before treating this run as air-gapped."
        )
    return "Model provider was not recorded."


def _render_audit_ledger(report: FindingReport) -> list[str]:
    """Four-line proof of how the review was run."""
    prov = report.provenance
    version = prov.repoLensVersion if prov and prov.repoLensVersion else "unknown"
    lines = ["", "---", "", "### Audit Ledger", "", f"- **Engine:** RepoLens {version}"]
    if prov is None:
        lines.append("- **Execution:** not recorded")
        lines.append("- **Data boundary:** Model provider was not recorded.")
        lines.append("- **Tree:** source was not recorded.")
        lines.append("")
        return lines
    bits: list[str] = []
    if prov.fastBrainSeconds is not None:
        bits.append(f"Fast Brain {_clock(prov.fastBrainSeconds)}")
    if prov.llmSeconds is not None:
        model = prov.model or "the configured model"
        bit = f"Slow Brain {_clock(prov.llmSeconds)} via `{model}`"
        waited = prov.queueWaitSeconds or 0
        if waited > 0:
            generating = max(0.0, prov.llmSeconds - waited)
            bit += f" (queued {_clock(waited)}, generating {_clock(generating)})"
        bits.append(bit)
    lines.append(
        "- **Execution:** " + (" | ".join(bits) if bits else "times were not recorded")
    )
    lines.append(f"- **Data boundary:** {_data_boundary(prov.provider)}")
    from repolens.provenance_attest import source_value

    place = source_value(prov)
    if place:
        lines.append(f"- **Tree:** {place}")
    else:
        lines.append("- **Tree:** source was not recorded.")
    lines.append("")
    return lines
