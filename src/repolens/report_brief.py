"""One fact set, with a reading for each audience of a gate report."""

from __future__ import annotations

from dataclasses import dataclass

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


def _next_step(confirmed: int, notes: int) -> str:
    if confirmed and notes:
        return "Fix the confirmed items and read the notes"
    if confirmed:
        return "Fix the confirmed items"
    if notes:
        return "Read the notes. They do not hold the release."
    return "Nothing in this area"


def _area_rows(report: FindingReport) -> tuple[AreaRow, AreaRow, AreaRow]:
    rows: list[AreaRow] = []
    for band, _name, label in _AREAS:
        issues = [issue for issue in report.issues if issue.priority == band]
        notes = sum(1 for issue in issues if issue.source == "llm")
        confirmed = len(issues) - notes
        rows.append(AreaRow(label, confirmed, notes, _next_step(confirmed, notes)))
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
            "Has issues. Confirmed items need a fix before calling this code good. "
            "The notes are a reading list. They do not hold the release."
        )
    if confirmed:
        return "Has issues. Confirmed items need a fix before calling this code good."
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


def _where(rows: tuple[AreaRow, ...], field: str) -> str:
    counted: list[tuple[int, str]] = []
    for row in rows:
        count = row.notes if field == "notes" else row.confirmed
        if count:
            counted.append((count, row.area))
    if not counted:
        return ""
    if field == "notes":
        phrases = [
            f"{_count_phrase(count, 'review note', 'review notes')} on {area}"
            for count, area in counted
        ]
        return _join_and(phrases)
    phrases = []
    for index, (count, area) in enumerate(counted):
        if index == 0:
            noun = "item" if count == 1 else "items"
            phrases.append(f"{count} {noun} in {area}")
        else:
            phrases.append(f"{count} in {area}")
    return _join_and(phrases)


def _for_leadership(
    report: FindingReport,
    rows: tuple[AreaRow, ...],
    gate_detail: str,
) -> str:
    confirmed = _where(rows, "confirmed")
    notes = _where(rows, "notes")
    if not report.issues and not _confirmed_unlisted(report):
        recorded = "Scanners, Fast Brain, and the model recorded nothing."
    elif not report.issues:
        recorded = (
            "This report records confirmed items and does not list them by area: "
            f"{_confirmed_unlisted(report)}."
        )
    else:
        bits: list[str] = []
        if confirmed:
            bits.append(f"Scanners and Fast Brain confirmed {confirmed}.")
        else:
            bits.append("Scanners and Fast Brain confirmed nothing.")
        if notes:
            bits.append(f"The model wrote {notes} for a person to read.")
        else:
            bits.append("The model wrote nothing.")
        recorded = " ".join(bits)
    from repolens.report import checklist_completeness

    completeness = checklist_completeness(report)
    percent = report.confidence if completeness is None else completeness
    return (
        f"{recorded} {gate_detail} Review completeness is {percent}%. "
        "That number is the share of checklist items answered or out of scope."
    )


def _for_architects(report: FindingReport) -> str:
    if not report.issues:
        return (
            "Security, Reliability, and Architecture are the P1, P2, and P3 sections, "
            "and this report lists no items in them."
        )
    return "Security, Reliability, and Architecture below are the P1, P2, and P3 sections."


def _for_developers(report: FindingReport) -> str:
    if not report.issues:
        return "There are no items to open in this report."
    return (
        "Each item below names the file, the line, how serious it is, whether it is "
        "confirmed or a review note, and the recommended change."
    )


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


def _severity_tally(issues: list) -> str:
    parts: list[str] = []
    for name in _SEVERITY_ORDER:
        count = sum(issue.severity.value == name for issue in issues)
        if count:
            parts.append(f"{count} {name.title()}")
    return " · ".join(parts)


def seriousness_line(report: FindingReport) -> str:
    """Confirmed items and review notes, each counted by seriousness."""
    confirmed = [issue for issue in report.issues if issue.source != "llm"]
    notes = [issue for issue in report.issues if issue.source == "llm"]
    parts: list[str] = []
    confirmed_tally = _severity_tally(confirmed)
    notes_tally = _severity_tally(notes)
    if confirmed_tally:
        parts.append(f"Confirmed: {confirmed_tally}.")
    if notes_tally:
        parts.append(f"Review notes, ranked by the model: {notes_tally}.")
    return " ".join(parts)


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
        lines.append(f"| {row.area} | {row.confirmed} | {row.notes} | {row.action} |")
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
        "forArchitects": brief.for_architects,
        "forDevelopers": brief.for_developers,
        "releaseGate": brief.release_gate,
        "confirmedCount": sum(1 for issue in report.issues if issue.source != "llm"),
        "reviewNoteCount": sum(1 for issue in report.issues if issue.source == "llm"),
    }
