"""Coverage matrix loading and evaluation against FindingReport gaps/issues."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from repolens.schema import Issue

# A missed marker whose id is no longer in coverage.missed (answered or N/A).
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


_COVERAGE_NA_RE = re.compile(
    r"^coverage:(?P<id>[^\s:]+)\s*:\s*N/A\s*[—\-]\s*(?P<reason>.+)$",
    re.IGNORECASE,
)
# The model often drops the coverage: prefix. Same id and N/A marker still counts.
_BARE_NA_RE = re.compile(
    r"^(?P<id>(?:sec|rel|arch)\.[^\s:]+)\s*:\s*N/A\s*[—\-]\s*(?P<reason>.+)$",
    re.IGNORECASE,
)

_PASS_TO_BAND = {
    "p1": "p1",
    "security": "p1",
    "p2": "p2",
    "reliability": "p2",
    "p3": "p3",
    "architecture": "p3",
}


@dataclass(frozen=True)
class CoverageEntry:
    id: str
    rule_id: str
    band: str
    full_audit_only: bool
    title: str
    playbook_anchor: str | None = None
    pack: str = "core"  # core | extended | meta


@dataclass(frozen=True)
class CoverageMatrix:
    entries: list[CoverageEntry]


@dataclass
class CoverageResult:
    covered: list[str] = field(default_factory=list)
    covered_notes: dict[str, str] = field(default_factory=dict)
    na: dict[str, str] = field(default_factory=dict)
    missed: list[str] = field(default_factory=list)
    invalid_na: dict[str, str] = field(default_factory=dict)


# Always-invalid N/A phrases (case-insensitive substring match).
_ALWAYS_LAZY_NA_PHRASES = (
    "not reviewed",
    "not explicitly reviewed",
    "not addressed in this document",
)

# Soft-lazy phrases: invalid unless a concrete out-of-scope justification is present.
_SOFT_LAZY_NA_PHRASES = (
    "could be improved",
    "partially addressed",
)

# A defect claim is not an out-of-scope answer. It stays invalid even when
# the sentence also names a surface, unless a concrete out-of-scope marker
# says the surface is absent.
_DEFECT_NA_PHRASES = (
    "does not include",
    "does not have",
    "lacks ",
    "lack of",
    "not designed for",
    "no comprehensive",
)

# Signals that a reason is a concrete out-of-scope justification (valid N/A).
_CONCRETE_NA_MARKERS = (
    "no http",
    "no html",
    "no sql",
    "no orm",
    "no network",
    "not present",
    "out of scope",
    "n/a for",
    "in pack",
    "in provided",
    "in reviewed",
    "desktop app",
)


def is_lazy_na_reason(reason: str) -> bool:
    """Return True when an N/A reason is lazy/invalid rather than concrete out-of-scope.

    Heuristics (spec §4): "not reviewed" / "not addressed in this document" are always
    lazy; "could be improved" / "partially addressed" are lazy without a concrete
    out-of-scope reason (e.g. no HTTP surface).
    """
    text = reason.strip().lower()
    if not text:
        return True

    if any(phrase in text for phrase in _ALWAYS_LAZY_NA_PHRASES):
        return True

    if any(phrase in text for phrase in _DEFECT_NA_PHRASES):
        has_concrete = any(marker in text for marker in _CONCRETE_NA_MARKERS)
        return not has_concrete

    if any(phrase in text for phrase in _SOFT_LAZY_NA_PHRASES):
        has_concrete = any(marker in text for marker in _CONCRETE_NA_MARKERS)
        return not has_concrete

    return False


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
    *,
    scores_present: bool,
) -> None:
    """Answer checklist rows the run already measured.

    OSV or Trivy answers the supply-chain question. A review that does not
    emit 1–10 scores closes that question as out of scope instead of leaving
    it unanswered.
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
    if not scores_present:
        _move_to_na(
            coverage,
            "arch.scores",
            "This review does not emit 1–10 scores. "
            "The gate and the three band scores are the review numbers.",
        )
    reopen_pack_scoped_ops(coverage)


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


def _defaults_coverage_path() -> Path:
    try:
        root = resources.files("repolens.rules") / "defaults"
        candidate = root / "coverage.json"
        if candidate.is_file():
            return Path(str(candidate))
    except (TypeError, FileNotFoundError, ModuleNotFoundError):
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)

    here = Path(__file__).resolve().parent / "rules" / "defaults" / "coverage.json"
    if here.is_file():
        return here
    raise FileNotFoundError("Could not locate rules defaults coverage.json")


def load_coverage_matrix() -> CoverageMatrix:
    path = _defaults_coverage_path()
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    entries_raw = raw.get("entries", [])
    if not isinstance(entries_raw, list):
        raise ValueError("coverage.json entries must be a list")

    entries: list[CoverageEntry] = []
    for item in entries_raw:
        if not isinstance(item, dict):
            continue
        cov_id = item.get("id")
        rule_id = item.get("rule_id")
        if not isinstance(cov_id, str) or not isinstance(rule_id, str):
            raise ValueError(f"coverage entry missing id/rule_id: {item!r}")
        band = str(item.get("band", "p3")).lower()
        title = str(item.get("title", cov_id))
        full_audit_only = bool(item.get("full_audit_only", False))
        pack = str(item.get("pack", "core")).lower()
        if pack not in {"core", "extended", "meta"}:
            raise ValueError(f"coverage {cov_id}: pack must be core|extended|meta")
        anchor = item.get("playbook_anchor")
        if anchor is not None and not isinstance(anchor, str):
            raise ValueError(f"coverage {cov_id}: playbook_anchor must be string or null")
        entries.append(
            CoverageEntry(
                id=cov_id,
                rule_id=rule_id,
                band=band,
                full_audit_only=full_audit_only,
                title=title,
                playbook_anchor=anchor,
                pack=pack,
            )
        )
    return CoverageMatrix(entries=entries)


def coverage_ids_for_pass(
    pass_id: str,
    *,
    full_audit: bool,
    enabled_rule_ids: Iterable[str],
) -> list[str]:
    band = _PASS_TO_BAND.get(pass_id.lower())
    if band is None:
        raise ValueError(f"Unknown pass_id: {pass_id}")

    enabled = set(enabled_rule_ids)
    matrix = load_coverage_matrix()
    selected: list[str] = []
    for entry in matrix.entries:
        if entry.band != band:
            continue
        if entry.rule_id not in enabled:
            continue
        if entry.full_audit_only and not full_audit:
            continue
        selected.append(entry.id)
    return selected


def parse_coverage_notes(gaps: Iterable[str]) -> dict[str, str]:
    """Map checklist id → N/A reason.

    A later lazy reason does not replace an earlier concrete one.
    """
    notes: dict[str, str] = {}
    for gap in gaps:
        text = gap.strip()
        match = _COVERAGE_NA_RE.match(text) or _BARE_NA_RE.match(text)
        if not match:
            continue
        cid = match.group("id")
        reason = match.group("reason").strip()
        previous = notes.get(cid)
        if previous is None or (is_lazy_na_reason(previous) and not is_lazy_na_reason(reason)):
            notes[cid] = reason
        elif is_lazy_na_reason(previous) and is_lazy_na_reason(reason):
            notes[cid] = reason
    return notes


_BAND_PASS = {
    "sec.": ("p1", "security"),
    "rel.": ("p2", "reliability"),
    "arch.": ("p3", "architecture"),
}

_FIX_POINTER = (
    "Findings under P1, P2, and P3 are the changes that make the product more secure and stable."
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
        return f"{label}. A finding in this report covers this question. Apply its recommended fix."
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
