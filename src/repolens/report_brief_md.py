"""Markdown and JSON projection of the audience brief."""

from __future__ import annotations

from repolens.plan_tiers import _plain_links
from repolens.report_brief import (
    AREA_TABLE_HEADER,
    ReviewBrief,
    checks_cell,
    issue_answer,
    review_brief,
    seriousness_line,
)
from repolens.schema import FindingReport

_AREA_LINKS = {
    "Security": "#p1-security",
    "Reliability": "#p2-bugs-reliability-performance",
    "Architecture": "#p3-architecture-quality",
}

_HOW_TO_READ = (
    "Findings are items a scanner or Fast Brain measured. "
    "Model notes are a reading list. Open questions are unfinished checklist rows. "
    "They are not findings. "
    "The findings total is Security, Reliability, and Architecture added together. "
    "Gate confidence is the lowest band score. "
    "Review completeness is how many checklist questions were answered. "
    "Neither number is a safety score."
)


def _product_markdown(brief: ReviewBrief) -> list[str]:
    if brief.confirmed_unlisted:
        return [
            "Confirmed items are not split into Security, Reliability, and Architecture "
            f"on this report: {brief.confirmed_unlisted}.",
            "",
        ]
    lines = list(AREA_TABLE_HEADER)
    for row in brief.for_product:
        href = _AREA_LINKS.get(row.area)
        area = f"[{row.area}]({href})" if href else row.area
        lines.append(
            f"| {area} | {checks_cell(row)} | {row.confirmed} | {row.notes} | "
            f"{row.open_count} | {row.action} |"
        )
    lines.append("")
    return lines


def brief_markdown(report: FindingReport) -> list[str]:
    brief = review_brief(report)
    lines = [
        f"**{issue_answer(report)}**",
        "",
        _HOW_TO_READ,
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
                "openQuestions": row.open_count,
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
