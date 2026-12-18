"""Checklist and plan-to-fix Markdown sections."""

from __future__ import annotations

import re
from dataclasses import dataclass

from repolens.coverage import (
    checklist_title,
    parse_coverage_notes,
)
from repolens.coverage_explain import _finding_for
from repolens.na_truth import CLEAN_BILL_NOT_SCOPE, INVENTORY_CONTRADICTION
from repolens.plan_tiers import _plan_bucket
from repolens.report_brief import SERIOUSNESS, area_name
from repolens.schema import FindingReport, Issue


def _render_durability_gaps_section(report: FindingReport) -> list[str]:
    """Render actionable durability gaps as checkboxes; omit coverage transport notes."""
    from repolens.coverage import drop_closed_checklist_gaps
    from repolens.report import is_coverage_transport_gap

    missed = set(report.coverage.missed) if report.coverage is not None else set()
    gaps = report.durabilityGaps
    if report.coverage is not None:
        gaps = drop_closed_checklist_gaps(list(gaps), missed=missed)
    real_gaps = [g for g in gaps if not is_coverage_transport_gap(g)]
    lines: list[str] = [
        "## Durability gaps",
        "",
        "A durability gap is a hole in the next review: a missing test, check, or log.",
        "",
    ]
    if real_gaps:
        for gap in real_gaps:
            lines.append(f"- [ ] {gap}")
    else:
        lines.append("_None called out._")
    lines.append("")
    return lines


def _checklist_counts(
    report: FindingReport,
) -> tuple[list[str], dict[str, str], list[str]] | None:
    cov = report.coverage
    na_from_gaps = parse_coverage_notes(report.durabilityGaps)
    missed_from_gaps = [
        g.split(":", 2)[1]
        for g in report.durabilityGaps
        if g.startswith("coverage:") and "missed" in g.lower()
    ]
    if cov is None and not na_from_gaps and not missed_from_gaps:
        return None
    covered = list(cov.covered) if cov is not None else []
    na = dict(cov.na) if cov is not None else dict(na_from_gaps)
    if cov is None:
        for cid, reason in na_from_gaps.items():
            na.setdefault(cid, reason)
    missed = list(cov.missed) if cov is not None else list(missed_from_gaps)
    return covered, na, missed


_CLEAN_BILL = re.compile(
    r"^no\b.*\b(?:issues?|vulnerabilit(?:y|ies)|problems?|bugs?|defects?|risks?)\b"
    r".*\b(?:found|detected|identified|observed)\b",
    re.IGNORECASE,
)

_GROUPS = (
    ("open", "Open", "{n} open"),
    ("tied", "Tied to a finding", "{n} tied to a finding"),
    ("unmatched", "No finding in this report", "{n} with no finding in this report"),
    ("measured", "Closed by a measurement", "{n} closed by a measurement"),
    ("note", "Closed by a review note", "{n} closed by a review note"),
    ("out_of_scope", "Out of scope", "{n} marked out of scope"),
)


@dataclass(frozen=True)
class QuestionRow:
    id: str
    title: str
    text: str


@dataclass(frozen=True)
class ReviewQuestions:
    open: tuple[QuestionRow, ...]
    tied: tuple[QuestionRow, ...]
    measured: tuple[QuestionRow, ...]
    note: tuple[QuestionRow, ...]
    unmatched: tuple[QuestionRow, ...]
    out_of_scope: tuple[QuestionRow, ...]


_OPEN_REASONS = frozenset({INVENTORY_CONTRADICTION, CLEAN_BILL_NOT_SCOPE})


def _open_sentence(cid: str, title: str, notes: dict[str, str]) -> str:
    detail = notes.get(cid, "")
    if detail not in _OPEN_REASONS:
        detail = "No finding and no measured fact closed this question."
    return f"{title} ({cid}). {detail}"


def _is_clean_bill(issue: Issue) -> bool:
    return issue.source == "llm" and _CLEAN_BILL.search(issue.title) is not None


def group_review_questions(report: FindingReport) -> ReviewQuestions | None:
    counted = _checklist_counts(report)
    if counted is None:
        return None
    covered, na, missed = counted
    notes = dict(report.coverage.coveredNotes) if report.coverage is not None else {}
    missed_notes = dict(report.coverage.missedNotes) if report.coverage is not None else {}
    open_rows: list[QuestionRow] = []
    tied_rows: list[QuestionRow] = []
    unmatched_rows: list[QuestionRow] = []
    measured_rows: list[QuestionRow] = []
    note_rows: list[QuestionRow] = []
    scope_rows: list[QuestionRow] = []
    for cid in missed:
        title = checklist_title(cid)
        open_rows.append(QuestionRow(cid, title, _open_sentence(cid, title, missed_notes)))
    for cid in covered:
        title = checklist_title(cid)
        if cid in notes:
            measured_rows.append(QuestionRow(cid, title, f"{title} ({cid}). {notes[cid]}"))
            continue
        issue = _finding_for(cid, report.issues)
        if issue is not None and _is_clean_bill(issue):
            note_rows.append(
                QuestionRow(
                    cid,
                    title,
                    (
                        f"{title} ({cid}). The model wrote “{issue.title}”. "
                        "The note does not ask for a fix."
                    ),
                )
            )
            continue
        if issue is None:
            unmatched_rows.append(
                QuestionRow(
                    cid,
                    title,
                    f"{title} ({cid}). No finding in this report covers this question.",
                )
            )
            continue
        band = area_name(issue.priority)
        seriousness = SERIOUSNESS[issue.severity.value]
        tied_rows.append(
            QuestionRow(
                cid,
                title,
                f"{title} ({cid}). Finding: “{issue.title}” · {band} · {seriousness}.",
            )
        )
    for cid, reason in na.items():
        title = checklist_title(cid)
        if cid == "arch.scores":
            scope_rows.append(QuestionRow(cid, title, f"{title} ({cid}). Measured: {reason}"))
            continue
        scope_rows.append(QuestionRow(cid, title, f"{title} ({cid}). Model: {reason}"))
    return ReviewQuestions(
        tuple(open_rows),
        tuple(tied_rows),
        tuple(measured_rows),
        tuple(note_rows),
        tuple(unmatched_rows),
        tuple(scope_rows),
    )


def _model_slice_line(report: FindingReport) -> str | None:
    """Say when Out of scope rows were judged on a diff slice, not the tree."""
    prov = report.provenance
    if prov is None or prov.llmPackFiles is None:
        return None
    packed = prov.llmPackFiles
    scanned = prov.fastBrainFiles
    if scanned is None and report.quality is not None and report.quality.filesScanned:
        scanned = report.quality.filesScanned
    if scanned is None or packed <= 0 or packed >= scanned:
        return None
    noun = "file" if packed == 1 else "files"
    return (
        f"Model: rows reflect the {packed:,} {noun} sent to the model "
        f"in this diff, not the whole {scanned:,}-file tree."
    )


def _scope_note(report: FindingReport, key: str) -> list[str]:
    if key != "out_of_scope":
        return []
    note = _model_slice_line(report)
    if not note:
        return []
    return [note, ""]


def _render_coverage_section(report: FindingReport) -> list[str]:
    """Render review questions when deep-mode coverage or coverage gaps exist."""
    grouped = group_review_questions(report)
    if grouped is None:
        return []
    floored = any(
        gap.startswith("metrics.vacuous_pass_confidence_floored:")
        for gap in report.durabilityGaps
    )
    parts = []
    for key, label, phrase in _GROUPS:
        rows = getattr(grouped, key)
        if not rows:
            continue
        if key == "out_of_scope" and floored:
            label = "Model said these do not apply"
        parts.append((key, label, phrase, rows))
    count = " · ".join(phrase.format(n=len(rows)) for _, _, phrase, rows in parts)
    lines = [
        "## Review questions",
        "",
        (
            "Open questions are the remaining checklist. Each other group records "
            "how a question was closed. The id in parentheses is the row in the "
            "coverage list. One unanswered question lowers its band by 4 points."
        ),
        "",
        f"- **{count}**",
        "",
    ]
    if floored:
        lines.extend(
            [
                "The confidence floor did not accept these lines as facts from the repository.",
                "",
            ]
        )
    for key, label, _, rows in parts:
        lines.extend([f"### {label}", "", *_scope_note(report, key)])
        for row in rows:
            prefix = "- [ ] " if label == "Open" else "- "
            lines.append(f"{prefix}{row.text}")
        lines.append("")
    return lines


def _package_named(package: str, blob: str) -> bool:
    """True when *package* appears as its own name, not as a prefix of a longer one."""
    if len(package) < 4:
        return False
    pattern = rf"(?<![A-Za-z0-9_]){re.escape(package)}(?![A-Za-z0-9_-])"
    return re.search(pattern, blob, flags=re.IGNORECASE) is not None


def _echoes_suppressed(issue: Issue, report: FindingReport) -> bool:
    """True when an active row restates an advisory the team already suppressed."""
    blob = " ".join(
        part
        for part in (
            issue.title,
            issue.explanation,
            issue.file,
            issue.packageName or "",
            issue.advisoryId or "",
        )
        if part
    ).lower()
    for row in report.suppressedIssues:
        other = row.issue
        if (
            issue.advisoryId
            and other.advisoryId
            and issue.advisoryId.strip().upper() == other.advisoryId.strip().upper()
        ):
            return True
        advisory = (other.advisoryId or "").strip()
        if len(advisory) >= 6 and advisory.lower() in blob:
            return True
        package = (other.packageName or "").strip()
        if _package_named(package, blob):
            return True
    return False


def plan_to_fix_lines(report: FindingReport) -> list[str]:
    from repolens.plan_tiers import render_plan_tiers

    confirmed = [
        issue
        for issue in report.issues
        if issue.source != "llm" and not _echoes_suppressed(issue, report)
    ]
    before = [issue for issue in confirmed if _plan_bucket(issue) == "before"]
    later = [issue for issue in confirmed if _plan_bucket(issue) == "later"]
    block = report.complexity
    hot = []
    if block is not None:
        hot = [
            row
            for row in block.hotspots
            if row.cyclomatic > block.cyclomaticHigh or row.cognitive > block.cognitiveHigh
        ]
    return render_plan_tiers(before, later, hot)
