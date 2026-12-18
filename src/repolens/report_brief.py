"""One fact set, with a reading for each audience of a gate report."""

from __future__ import annotations

from dataclasses import dataclass

from repolens.plan_tiers import _plain_links, _plan_bucket, audience_fix_phrase
from repolens.schema import FindingReport

_SEVERITY_ORDER = ("CRITICAL", "HIGH", "MEDIUM", "LOW")


_AREAS = (
    ("P1", "Security", "Security"),
    ("P2", "Reliability", "Reliability"),
    ("P3", "Architecture", "Architecture"),
)

SERIOUSNESS = {
    "CRITICAL": "Critical",
    "HIGH": "High",
    "MEDIUM": "Medium",
    "LOW": "Low",
}


@dataclass(frozen=True)
class AreaRow:
    area: str
    confirmed: int
    notes: int
    action: str


@dataclass(frozen=True)
class ReviewBrief:
    """The same facts, phrased for each reader of the report."""

    for_everyone: str
    for_leadership: str
    for_product: tuple[AreaRow, AreaRow, AreaRow]
    for_architects: str
    for_developers: str
    release_gate: str
    release_gate_detail: str
    confirmed_unlisted: str


def area_name(priority: str) -> str:
    for band, name, _label in _AREAS:
        if band == priority:
            return name
    return priority


def _count_phrase(count: int, singular: str, plural: str) -> str:
    if count == 1:
        return f"1 {singular}"
    return f"{count} {plural}"


def _next_step(blocking: int, confirmed: int, notes: int, open_count: int) -> str:
    if blocking and notes:
        return "Fix the confirmed Critical or High items and read the notes"
    if blocking:
        return "Fix the confirmed Critical or High items"
    if confirmed and notes:
        return "Read the confirmed items and the notes. They do not fail the release."
    if confirmed:
        return "Read the confirmed items. They do not fail the release."
    if notes:
        return "Read the notes. They do not hold the release."
    opened = "Read the open questions. They lower this score and are not findings."
    return opened if open_count else "Nothing in this area"


def _area_rows(report: FindingReport) -> tuple[AreaRow, AreaRow, AreaRow]:
    rows: list[AreaRow] = []
    for band, _name, label in _AREAS:
        issues = [issue for issue in report.issues if issue.priority == band]
        notes = sum(1 for issue in issues if issue.source == "llm")
        confirmed = len(issues) - notes
        blocking = sum(
            1
            for issue in issues
            if issue.source != "llm" and issue.severity.value in {"CRITICAL", "HIGH"}
        )
        missed = report.coverage.missed if report.coverage is not None else ()
        prefix = {"Security": "sec.", "Reliability": "rel.", "Architecture": "arch."}[label]
        open_count = sum(cid.startswith(prefix) for cid in missed)
        rows.append(
            AreaRow(label, confirmed, notes, _next_step(blocking, confirmed, notes, open_count))
        )
    return (rows[0], rows[1], rows[2])


def _release_gate(report: FindingReport) -> tuple[str, str]:
    blocking = report.summary.critical + report.summary.high
    if blocking:
        return (
            "Failed",
            "Scanners or Fast Brain confirmed a critical or high item.",
        )
    return (
        "Passed",
        "Scanners and Fast Brain confirmed no critical or high item.",
    )


def _confirmed_unlisted(report: FindingReport) -> str:
    if report.issues:
        return ""
    counts = (
        (report.summary.critical, "critical"),
        (report.summary.high, "high"),
        (report.summary.medium, "medium"),
        (report.summary.low, "low"),
    )
    parts = [_count_phrase(count, name, name) for count, name in counts if count]
    return ", ".join(parts)


def _for_everyone(report: FindingReport, rows: tuple[AreaRow, ...], gate: str) -> str:
    confirmed = sum(row.confirmed for row in rows)
    notes = sum(row.notes for row in rows)
    if not report.issues and not _confirmed_unlisted(report):
        return "Nothing was recorded. This review has nothing to fix and nothing to read."
    if not report.issues:
        if gate == "Failed":
            return (
                "Has issues. The release gate failed. "
                "This report does not list the items one by one."
            )
        return (
            "Has issues. Confirmed items are recorded and this report "
            "does not list them one by one."
        )
    if not confirmed and not notes:
        return "Nothing was recorded. This review has nothing to fix and nothing to read."
    if gate == "Failed":
        return "Has issues. The release gate failed. Do not call this code good yet."
    if confirmed and notes:
        return (
            "The release gate passed. The confirmed items are Medium or Low, "
            "and the notes are a reading list. Neither fails the release."
        )
    if confirmed:
        return (
            "The release gate passed. The confirmed items are Medium or Low. "
            "They do not fail the release."
        )
    return (
        "The release gate passed. The notes are a reading list for a person. "
        "They do not hold the release."
    )


def _join_and(phrases: list[str]) -> str:
    if not phrases:
        return ""
    if len(phrases) == 1:
        return phrases[0]
    if len(phrases) == 2:
        return f"{phrases[0]} and {phrases[1]}"
    return ", ".join(phrases[:-1]) + ", and " + phrases[-1]


def _completeness_phrase(report: FindingReport) -> str:
    from repolens.report import checklist_completeness

    completeness = checklist_completeness(report)
    coverage = report.coverage
    if completeness is None or coverage is None:
        return ""
    done = len(coverage.covered) + len(coverage.na)
    total = done + len(coverage.missed)
    return f"{completeness}% review completeness ({done}/{total})"


def _for_leadership(
    report: FindingReport,
    rows: tuple[AreaRow, ...],
    gate_detail: str,
) -> str:
    del rows, gate_detail
    blockers = report.summary.critical + report.summary.high
    if blockers:
        gate = f"Release gate failed ({_count_phrase(blockers, 'blocker', 'blockers')})."
    else:
        gate = "Release gate passed (0 blockers)."
    if not report.issues and not _confirmed_unlisted(report):
        return f"{gate} Nothing was recorded on this run."
    if not report.issues:
        return (
            f"{gate} Confirmed items are counted and not listed by area: "
            f"{_confirmed_unlisted(report)}."
        )
    parts = [_confirmed_phrase(report), _notes_phrase(report)]
    completeness = _completeness_phrase(report)
    if completeness:
        parts.append(completeness)
    if len(parts) == 2 and " and " in parts[0]:
        body = f"{parts[0]}, and {parts[1]}"
    else:
        body = _join_and(parts)
    return f"{gate} {body}."


def _band_issues(report: FindingReport, band: str) -> list:
    return [issue for issue in report.issues if issue.priority == band]


def _confirmed_phrase(report: FindingReport) -> str:
    groups: list[str] = []
    for band, name, _label in _AREAS:
        issues = [issue for issue in _band_issues(report, band) if issue.source != "llm"]
        if not issues:
            continue
        parts: list[str] = []
        for sev in _SEVERITY_ORDER:
            count = sum(issue.severity.value == sev for issue in issues)
            if not count:
                continue
            label = SERIOUSNESS[sev]
            noun = f"confirmed {label} item"
            parts.append(_count_phrase(count, noun, f"{noun}s"))
        groups.append(f"{_join_and(parts)} in {name}")
    if not groups:
        return "No confirmed items"
    return _join_and(groups)


def _notes_phrase(report: FindingReport) -> str:
    counted = [
        (len([issue for issue in _band_issues(report, band) if issue.source == "llm"]), name)
        for band, name, _label in _AREAS
    ]
    counted = [(count, name) for count, name in counted if count]
    if not counted:
        return "no AI review notes"
    phrases: list[str] = []
    for index, (count, name) in enumerate(counted):
        if index == 0:
            phrases.append(
                _count_phrase(
                    count,
                    "non-blocking AI review note",
                    "non-blocking AI review notes",
                )
                + f" in {name}"
            )
        else:
            phrases.append(f"{count} in {name}")
    return _join_and(phrases)


def _link_sentence(labels: list[tuple[str, str]]) -> str:
    if not labels:
        return ""
    linked = [f"[{label}](#{slug})" for label, slug in labels]
    return f" Start with {_join_and(linked)}."


def _for_architects(report: FindingReport) -> str:
    facts: list[str] = []
    links: list[tuple[str, str]] = []
    graph = report.graph
    if graph is not None:
        facts.append(
            f"{_count_phrase(graph.cycleCount, 'import cycle', 'import cycles')} "
            f"across {_count_phrase(graph.moduleCount, 'module', 'modules')}"
        )
        orphans = len(graph.unreferencedModules or [])
        facts.append(_count_phrase(orphans, "unreferenced module", "unreferenced modules"))
        links.append(("Module dependencies", "module-dependencies"))
    block = report.complexity
    if block is not None and block.hotspots:
        hot = block.hotspots[0]
        facts.append(
            f"highest complexity hotspot `{hot.function}` ({hot.cyclomatic}/{hot.cognitive})"
        )
        links.append(("Complexity", "complexity-fast-brain"))
    if not facts:
        return "No import graph and no complexity hotspots were measured on this run."
    sentence = _join_and(facts)
    sentence = sentence[0].upper() + sentence[1:]
    return f"{sentence}.{_link_sentence(links)}"


def _place(issue: object) -> str:
    file = str(getattr(issue, "file", "")).replace("\\", "/")
    name = file.rsplit("/", 1)[-1] or file
    return f"{name}:{getattr(issue, 'line', 1)}"


def _for_developers(report: FindingReport) -> str:
    confirmed = [issue for issue in report.issues if issue.source != "llm"]
    blocking = [issue for issue in confirmed if _plan_bucket(issue) == "before"]
    named = blocking or confirmed
    shown = [_place(issue) for issue in named[:3]]
    extra = len(named) - len(shown)
    where = ""
    if shown:
        listed = ", ".join(shown)
        if extra:
            listed += f" (+{extra} more)"
        where = f" ({listed})"
    bits = [audience_fix_phrase(len(blocking), len(named), where)]
    block = report.whatBreaks if isinstance(report.whatBreaks, dict) and report.whatBreaks else None
    if block is not None:
        gap = len(block.get("callersWithoutTests") or [])
        bits.append(
            f"{_count_phrase(gap, 'changed file', 'changed files')} "
            "with callers and no importing tests"
        )
    notes = sum(1 for issue in report.issues if issue.source == "llm")
    bits.append(f"{_count_phrase(notes, 'AI review note', 'AI review notes')} to skim")
    links = [("Plan to fix", "plan-to-fix")]
    if block is not None:
        links.append(("What breaks", "what-breaks"))
    return f"{_join_and(bits)}.{_link_sentence(links)}"


def issue_answer(report: FindingReport) -> str:
    """The gate result, then confirmed items and model notes as separate counts."""
    count = len(report.issues)
    if count == 0 and not _confirmed_unlisted(report):
        return "No."
    blockers = report.summary.critical + report.summary.high
    if blockers:
        word = "blocker" if blockers == 1 else "blockers"
        gate = f"Gate failed — {blockers} {word}"
    else:
        gate = "Gate passed — 0 blockers"
    if count == 0:
        return f"{gate}. The confirmed items are counted and not listed one by one."
    confirmed = sum(1 for issue in report.issues if issue.source != "llm")
    notes = count - confirmed
    confirmed_text = _count_phrase(confirmed, "confirmed item", "confirmed items")
    notes_text = _count_phrase(notes, "AI review note", "AI review notes")
    return f"{gate} ({confirmed_text}, {notes_text})."


def _impact_clause(issues: list, *, model: bool) -> str:
    blocking: list[str] = []
    clear: list[str] = []
    for name in _SEVERITY_ORDER:
        count = sum(issue.severity.value == name for issue in issues)
        if not count:
            continue
        bucket = clear if model or name in {"MEDIUM", "LOW"} else blocking
        bucket.append(f"{count} {name.title()}")
    parts: list[str] = []
    if blocking:
        parts.append(f"{', '.join(blocking)} — fails the release")
    if clear:
        parts.append(f"{', '.join(clear)} — does not fail the release")
    return ". ".join(parts)


def release_impact(report: FindingReport) -> list[tuple[str, str]]:
    """Each rank, with the release result in the same phrase."""
    confirmed = [issue for issue in report.issues if issue.source != "llm"]
    notes = [issue for issue in report.issues if issue.source == "llm"]
    rows: list[tuple[str, str]] = []
    confirmed_clause = _impact_clause(confirmed, model=False)
    notes_clause = _impact_clause(notes, model=True)
    if confirmed_clause:
        rows.append(("Confirmed", confirmed_clause))
    if notes_clause:
        rows.append(("Model rank", notes_clause))
    return rows


def seriousness_line(report: FindingReport) -> str:
    """Confirmed items and review notes, each counted with its release result."""
    return " ".join(f"{label}: {value}." for label, value in release_impact(report))


_RANK_WORD = {
    "CRITICAL": "Critical",
    "HIGH": "High",
    "MEDIUM": "Medium",
    "LOW": "Low",
}


def rank_label(severity: str, kind: str) -> str:
    """The rank a card shows, with whether that rank fails the release."""
    word = _RANK_WORD.get(severity, severity)
    if kind == "kind-note":
        return f"{word}, model rank, does not fail the release"
    if word in {"Medium", "Low"}:
        return f"{word}, does not fail the release"
    return f"{word}, fails the release"


def review_brief(report: FindingReport) -> ReviewBrief:
    """One fact set, with a reading for each audience."""
    rows = _area_rows(report)
    gate, gate_detail = _release_gate(report)
    return ReviewBrief(
        for_everyone=_for_everyone(report, rows, gate),
        for_leadership=_for_leadership(report, rows, gate_detail),
        for_product=rows,
        for_architects=_for_architects(report),
        for_developers=_for_developers(report),
        release_gate=gate,
        release_gate_detail=gate_detail,
        confirmed_unlisted=_confirmed_unlisted(report),
    )


def audit_outcome(report: FindingReport) -> str:
    """The line a non-technical reader can repeat."""
    return review_brief(report).for_everyone


_AREA_LINKS = {
    "Security": "#p1-security",
    "Reliability": "#p2-bugs-reliability-performance",
    "Architecture": "#p3-architecture-quality",
}


def _product_markdown(brief: ReviewBrief) -> list[str]:
    if brief.confirmed_unlisted:
        return [
            "Confirmed items are not split into Security, Reliability, and Architecture "
            f"on this report: {brief.confirmed_unlisted}.",
            "",
        ]
    lines = [
        "| Area | Confirmed | Review notes | Next step |",
        "|------|----------:|-------------:|-----------|",
    ]
    for row in brief.for_product:
        href = _AREA_LINKS.get(row.area)
        area = f"[{row.area}]({href})" if href else row.area
        lines.append(f"| {area} | {row.confirmed} | {row.notes} | {row.action} |")
    lines.append("")
    return lines


def brief_markdown(report: FindingReport) -> list[str]:
    brief = review_brief(report)
    lines = [
        f"**{issue_answer(report)}**",
        "",
        "### For everyone",
        "",
        f"**{brief.for_everyone}**",
        "",
        "### For leadership",
        "",
        brief.for_leadership,
        "",
        "### For product",
        "",
        *_product_markdown(brief),
        "### For architects",
        "",
        brief.for_architects,
        "",
        "### For developers",
        "",
        brief.for_developers,
        "",
    ]
    seriousness = seriousness_line(report)
    if seriousness:
        lines.extend([seriousness, ""])
    return lines


def brief_payload(report: FindingReport) -> dict[str, object]:
    """The audience readings, for the JSON file beside the Markdown."""
    brief = review_brief(report)
    return {
        "forEveryone": brief.for_everyone,
        "forLeadership": brief.for_leadership,
        "forProduct": [
            {
                "area": row.area,
                "confirmed": row.confirmed,
                "reviewNotes": row.notes,
                "nextStep": row.action,
            }
            for row in brief.for_product
        ],
        "forArchitects": _plain_links(brief.for_architects),
        "forDevelopers": _plain_links(brief.for_developers),
        "releaseGate": brief.release_gate,
        "confirmedCount": sum(1 for issue in report.issues if issue.source != "llm"),
        "reviewNoteCount": sum(1 for issue in report.issues if issue.source == "llm"),
    }
