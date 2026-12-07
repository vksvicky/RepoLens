"""Coverage types, the checklist file, and N/A notes.

``repolens.coverage`` re-exports these names. ``repolens.coverage_explain``
imports them from here, so the two do not import each other.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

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
