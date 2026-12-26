"""Coverage answers for a review. Types and evaluation live next door.

``CoverageResult`` and the checklist loader are in ``coverage_model``.
Wording and evaluation are in ``coverage_explain``. This module re-exports
both so existing imports keep working, and it does not form a cycle.
"""

from __future__ import annotations

import re

from repolens.coverage_explain import (
    checklist_title,
    evaluate_coverage,
    explain_answered,
    explain_missed_id,
    hollow_pass_note,
    reopen_hollow_bands,
)
from repolens.coverage_model import (
    CoverageEntry,
    CoverageMatrix,
    CoverageResult,
    coverage_ids_for_pass,
    is_lazy_na_reason,
    load_coverage_matrix,
    parse_coverage_notes,
)

_STALE_MISSED_RE = re.compile(
    r"^(?:coverage:\s*)?((?:sec|rel|arch)\.[a-z0-9_]+)\s*:\s*missed\b",
    re.IGNORECASE,
)
_CHECKLIST_ID_RE = re.compile(r"(?:sec|rel|arch)\.[a-z0-9_]+", re.IGNORECASE)
_BARE_CHECKLIST_ID_RE = re.compile(
    r"^(?:coverage:)?(?:sec|rel|arch)\.[a-z0-9_]+$",
    re.IGNORECASE,
)
_GENERIC_MISSED = "neither issue nor N/A"


def drop_closed_checklist_gaps(gaps: list[str], *, missed: set[str]) -> list[str]:
    """Drop a closed checklist line, and keep one line per question still open.

    N/A answers stay in the list for evaluation. A line with no checklist id stays.
    Two lines for the same unanswered id collapse to the one that carries a reason.
    """
    open_ids = {cid.lower() for cid in missed}
    kept: list[str] = []
    for gap in gaps:
        match = _STALE_MISSED_RE.match(gap.strip())
        if match and match.group(1).lower() not in open_ids:
            continue
        kept.append(gap)
    return _one_line_per_open_id(kept, open_ids)


def _detail_rank(gap: str) -> tuple[int, int]:
    text = gap.strip()
    if _BARE_CHECKLIST_ID_RE.fullmatch(text):
        return (0, len(text))
    if _GENERIC_MISSED in text:
        return (1, len(text))
    return (2, len(text))


def _one_line_per_open_id(gaps: list[str], open_ids: set[str]) -> list[str]:
    chosen: dict[str, tuple[tuple[int, int], str]] = {}
    first_at: dict[str, int] = {}
    other: list[tuple[int, str]] = []
    for index, gap in enumerate(gaps):
        ids = {match.group(0).lower() for match in _CHECKLIST_ID_RE.finditer(gap)}
        owned = ids & open_ids
        if len(ids) == 1 and len(owned) == 1:
            cid = next(iter(owned))
            rank = _detail_rank(gap)
            previous = chosen.get(cid)
            if previous is None or rank > previous[0]:
                chosen[cid] = (rank, gap)
            first_at.setdefault(cid, index)
            continue
        other.append((index, gap))
    merged = other + [(first_at[cid], chosen[cid][1]) for cid in chosen]
    merged.sort(key=lambda item: item[0])
    return [gap for _index, gap in merged]


def _listed(coverage: CoverageResult, cid: str) -> bool:
    return (
        cid in coverage.covered
        or cid in coverage.na
        or cid in coverage.missed
        or cid in coverage.invalid_na
    )


def _move_to_covered(coverage: CoverageResult, cid: str, note: str) -> None:
    if cid in coverage.covered or not _listed(coverage, cid):
        return
    coverage.na.pop(cid, None)
    coverage.invalid_na.pop(cid, None)
    if cid in coverage.missed:
        coverage.missed.remove(cid)
    coverage.covered.append(cid)
    coverage.covered_notes[cid] = note


def _move_to_na(coverage: CoverageResult, cid: str, reason: str) -> None:
    if cid in coverage.covered or not _listed(coverage, cid):
        return
    coverage.invalid_na.pop(cid, None)
    if cid in coverage.missed:
        coverage.missed.remove(cid)
    coverage.na[cid] = reason


def answer_measured_checklist(
    coverage: CoverageResult,
    scanner_runs: object,
    files: object = None,
) -> dict[str, str]:
    """Answer the supply-chain row when OSV or Trivy already ran.

    Inventory surfaces close or reopen the questions they can answer. Returns
    each model N/A the inventory contradicted, with the model's reason.
    """
    ran: set[str] = set()
    for run in scanner_runs or []:
        if getattr(run, "status", "") != "ran":
            continue
        ran.add(str(getattr(run, "tool", "")).lower())
    tools = [label for label in ("OSV", "Trivy") if label.lower() in ran]
    if tools:
        named = " and ".join(tools)
        _move_to_covered(
            coverage,
            "sec.deps_supply_chain",
            f"{named} ran. The supply-chain section records that result.",
        )
    reopen_pack_scoped_ops(coverage)
    from repolens.measured_surface import answer_absent_surfaces

    return answer_absent_surfaces(coverage, files)


def close_unscored_checklist(coverage: CoverageResult) -> None:
    """Close the 1–10 score question when this review does not emit those scores."""
    _move_to_na(
        coverage,
        "arch.scores",
        "This review does not emit 1–10 scores. "
        "The gate and the three band scores are the review numbers.",
    )


# A small diff pack is not evidence that the running system has no recovery,
# locking, or logging. Those answers stay unfinished instead of "does not apply".
_OPS_CHECKLIST = ("rel.concurrency", "rel.error_recovery", "arch.observability")
_PACK_SCOPE = (
    "the pack",
    "this pack",
    "in pack",
    "reviewed file",
    "reviewed files",
    "provided file",
    "provided files",
    "this diff",
    "the diff",
    "change-set",
    "changeset",
    "change set",
    "not reviewed",
)


def reopen_pack_scoped_ops(coverage: CoverageResult) -> None:
    """A pack-sized excuse does not close an operations checklist item."""
    for cid in _OPS_CHECKLIST:
        reason = coverage.na.get(cid)
        if not reason:
            continue
        text = reason.lower()
        pack_scoped = any(phrase in text for phrase in _PACK_SCOPE)
        if not pack_scoped and not is_lazy_na_reason(reason):
            continue
        coverage.na.pop(cid, None)
        coverage.invalid_na[cid] = reason
        if cid not in coverage.missed:
            coverage.missed.append(cid)


__all__ = [
    "CoverageEntry",
    "CoverageMatrix",
    "CoverageResult",
    "answer_measured_checklist",
    "checklist_title",
    "close_unscored_checklist",
    "coverage_ids_for_pass",
    "drop_closed_checklist_gaps",
    "evaluate_coverage",
    "explain_answered",
    "explain_missed_id",
    "hollow_pass_note",
    "is_lazy_na_reason",
    "load_coverage_matrix",
    "parse_coverage_notes",
    "reopen_hollow_bands",
    "reopen_pack_scoped_ops",
]
