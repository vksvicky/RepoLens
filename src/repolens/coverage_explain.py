"""Checklist wording and coverage evaluation.

``repolens.coverage`` re-exports these names.
"""

from __future__ import annotations

from collections.abc import Iterable

from repolens.coverage_model import (
    CoverageResult,
    is_lazy_na_reason,
    load_coverage_matrix,
    parse_coverage_notes,
)
from repolens.schema import Issue

_BAND_PASS = {
    "sec.": ("p1", "security"),
    "rel.": ("p2", "reliability"),
    "arch.": ("p3", "architecture"),
}

_FIX_POINTER = (
    "Findings under Security, Reliability, and Architecture are the changes "
    "that make the product more secure and stable."
)

# The title alone does not say which scores the question asked for.
_SCORES_IN_WORDS = (
    "the 1–10 scores for architecture, security, maintainability, "
    "performance, scalability, and production readiness"
)


def checklist_title(cid: str) -> str:
    """Human title for a checklist id. Unknown ids stay as the id."""
    for entry in load_coverage_matrix().entries:
        if entry.id == cid:
            return entry.title
    return cid


def _question_label(cid: str) -> str:
    title = checklist_title(cid)
    if cid == "arch.scores":
        return f"{title}: {_SCORES_IN_WORDS} ({cid})"
    if title == cid:
        return cid
    return f"{title} ({cid})"


def _timed_out_band(cid: str, gaps: Iterable[str]) -> str | None:
    for prefix, (band, name) in _BAND_PASS.items():
        if not cid.startswith(prefix):
            continue
        marker = f"(pass: {band})"
        for gap in gaps:
            if marker in gap and "timed out" in gap.lower():
                return name
    return None


def hollow_pass_note(gaps: Iterable[str], prefix: str) -> str | None:
    """Name a band whose pass returned nothing, so the score cannot look finished."""
    spec = _BAND_PASS.get(prefix)
    if spec is None:
        return None
    name, band = spec
    marker = f"metrics.vacuous_pass_floor_skipped:{name}="
    kind: str | None = None
    for gap in gaps:
        text = str(gap)
        if not text.startswith(marker):
            continue
        if "no_analysis_evidence" in text:
            kind = "empty"
        elif "pass_degraded" in text:
            kind = "degraded"
    if kind == "empty":
        return f"{name} ({band}) returned no analysis evidence. The 75% floor was not applied"
    if kind == "degraded":
        return f"{name} ({band}) did not finish. The 75% floor was not applied"
    return None


def reopen_hollow_bands(result: CoverageResult, gaps: Iterable[str]) -> CoverageResult:
    """Leave a hollow pass's questions unanswered.

    An N/A line from another pass must not close security, reliability, or
    architecture when that pass itself returned no analysis.
    """
    gap_list = list(gaps)
    prefixes = [prefix for prefix in _BAND_PASS if hollow_pass_note(gap_list, prefix)]
    if not prefixes:
        return result
    na = dict(result.na)
    missed = list(result.missed)
    invalid = dict(result.invalid_na)
    for cid in list(na):
        if any(cid.startswith(prefix) for prefix in prefixes):
            na.pop(cid)
            invalid.pop(cid, None)
            if cid not in missed:
                missed.append(cid)
    for cid in list(invalid):
        if any(cid.startswith(prefix) for prefix in prefixes) and cid not in missed:
            invalid.pop(cid)
            missed.append(cid)
    return CoverageResult(
        covered=list(result.covered),
        covered_notes=dict(result.covered_notes),
        na=na,
        missed=missed,
        invalid_na=invalid,
    )


def explain_missed_id(cid: str, gaps: Iterable[str]) -> str:
    """What the reader does when a checklist question was not answered."""
    label = _question_label(cid)
    gap_list = list(gaps)
    for prefix in _BAND_PASS:
        note = hollow_pass_note(gap_list, prefix)
        if cid.startswith(prefix) and note:
            name, band = _BAND_PASS[prefix]
            if "did not finish" in note:
                reason = f"{name} ({band}) did not finish, so this question is unanswered."
            else:
                reason = (
                    f"{name} ({band}) returned no analysis evidence, "
                    "so this question is unanswered."
                )
            return f"{label}. {reason} {_FIX_POINTER}"
    band = _timed_out_band(cid, gap_list)
    if band is not None:
        return (
            f"{label}. The {band} pass timed out before the first token. "
            "Finished passes are kept. Re-run when the local model is free. "
            f"{_FIX_POINTER}"
        )
    related = [gap.strip() for gap in gaps if cid in gap]
    if any("lazy n/a rejected" in gap.lower() or "not reviewed" in gap.lower() for gap in related):
        return (
            f"{label}. The review marked this as not looked at. "
            "Re-run so it is closed with a finding or a fact from this repository. "
            f"{_FIX_POINTER}"
        )
    return (
        f"{label}. This question has no finding and no fact from this repository. "
        "Re-run so it is answered. "
        f"{_FIX_POINTER}"
    )


def explain_answered(cid: str, issues: Iterable[Issue]) -> str:
    """Point an answered question at the finding the reader should fix."""
    label = _question_label(cid)
    issue = _finding_for(cid, issues)
    if issue is None:
        return f"{label}. No finding in this report covers this question."
    return f"{label}. See “{issue.title}” under {issue.priority} and apply its recommended fix."


def _finding_for(cov_id: str, issues: Iterable[Issue]) -> Issue | None:
    """Link a question to a finding by its theme or its full coverage id."""
    from repolens.themes import canonicalize_coverage_id, theme_id_for_category

    canon = canonicalize_coverage_id(cov_id)
    needle = canon.lower()
    for issue in issues:
        mapped = theme_id_for_category(issue.category)
        if mapped == canon:
            return issue
        hay = " ".join(
            [
                issue.title,
                issue.explanation,
                issue.category,
                issue.impact,
                issue.recommendedFix,
            ]
        ).lower()
        if needle in hay:
            return issue
    return None


def _issue_addresses(cov_id: str, issues: Iterable[Issue]) -> bool:
    return _finding_for(cov_id, issues) is not None


def evaluate_coverage(
    ids: Iterable[str],
    issues: Iterable[Issue],
    gaps: Iterable[str],
    *,
    seeded_na: dict[str, str] | None = None,
    seeded_covered: dict[str, str] | None = None,
) -> CoverageResult:
    from repolens.themes import canonicalize_coverage_id

    wanted: list[str] = []
    seen: set[str] = set()
    for raw_id in ids:
        cov_id = canonicalize_coverage_id(raw_id)
        if cov_id in seen:
            continue
        seen.add(cov_id)
        wanted.append(cov_id)

    seed_na = {canonicalize_coverage_id(k): v for k, v in (seeded_na or {}).items()}
    seed_cov = {canonicalize_coverage_id(k): v for k, v in (seeded_covered or {}).items()}
    na_raw = parse_coverage_notes(gaps)
    na = {
        **seed_na,
        **{canonicalize_coverage_id(cid): reason for cid, reason in na_raw.items()},
    }
    issue_list = list(issues)
    covered: list[str] = []
    covered_notes: dict[str, str] = {}
    missed: list[str] = []
    result_na: dict[str, str] = {}
    invalid_na: dict[str, str] = {}

    for cov_id in wanted:
        # Issues win over N/A when evidence exists (alias notes must not hide findings).
        if _issue_addresses(cov_id, issue_list):
            covered.append(cov_id)
            continue
        if cov_id in seed_cov:
            covered.append(cov_id)
            covered_notes[cov_id] = seed_cov[cov_id]
            continue
        if cov_id in na:
            reason = na[cov_id]
            if is_lazy_na_reason(reason):
                missed.append(cov_id)
                invalid_na[cov_id] = reason
            else:
                result_na[cov_id] = reason
            continue
        missed.append(cov_id)

    return CoverageResult(
        covered=covered,
        covered_notes=covered_notes,
        na=result_na,
        missed=missed,
        invalid_na=invalid_na,
    )
