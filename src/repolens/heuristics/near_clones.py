"""Near-clone detection (Fast Brain — line/hash only, no AST)."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from repolens.config import NearClonesConfig
from repolens.heuristics.mega_files import is_mega_file_excluded
from repolens.heuristics.near_clones_skip import (
    SkipWindow,
    py_import_region_mask,
    should_skip_window,
)
from repolens.inventory import FileEntry
from repolens.schema import Issue, Severity

CODE_SUFFIXES = {".py", ".pyi", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".kt"}

DEFAULT_NEAR_CLONE_EXCLUDE_GLOBS: tuple[str, ...] = (
    "**/migrations/**",
    "**/*_pb2.py",
    "**/generated/**",
)


@dataclass(frozen=True)
class PairHit:
    """Matching window between two files (physical + normalised line ranges).

    Physical ranges are inclusive 1-based line numbers for reporting.
    Normalised ranges use half-open indices ``[norm_start, norm_end)`` over
    blank-stripped lines (same convention as :class:`WindowHit`).
    """

    file_a: str
    file_b: str
    phys_start_a: int
    phys_end_a: int
    phys_start_b: int
    phys_end_b: int
    norm_start_a: int
    norm_end_a: int
    norm_start_b: int
    norm_end_b: int


@dataclass(frozen=True)
class CloneBlock:
    """Coalesced near-clone region for one file pair."""

    file_a: str
    file_b: str
    phys_start_a: int
    phys_end_a: int
    phys_start_b: int
    phys_end_b: int
    occurrences: int


@dataclass(frozen=True)
class WindowHit:
    """One sliding-window content hash with physical and normalised line bounds."""

    hash: str
    phys_start: int
    phys_end: int
    norm_start: int
    norm_end: int


def normalize_lines(text: str) -> tuple[list[str], list[int]]:
    """Drop blank lines; map each kept line to its 1-based physical line number."""
    norm: list[str] = []
    phys: list[int] = []
    for i, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue
        norm.append(raw.lstrip())
        phys.append(i)
    return norm, phys


def window_hash(lines: Sequence[str]) -> str:
    """Stable truncated SHA-256 of normalised window text."""
    payload = "\n".join(lines).encode()
    return hashlib.sha256(payload).hexdigest()[:16]


def iter_windows(
    norm: list[str],
    phys: list[int],
    *,
    window: int,
    stride: int,
) -> Iterator[WindowHit]:
    """Yield sliding windows over normalised lines with physical line bounds."""
    if len(norm) != len(phys):
        msg = "norm and phys must have the same length"
        raise ValueError(msg)
    if window <= 0 or stride <= 0:
        msg = "window and stride must be positive"
        raise ValueError(msg)
    if len(norm) < window:
        return
    for start in range(0, len(norm) - window + 1, stride):
        end = start + window
        chunk = norm[start:end]
        yield WindowHit(
            hash=window_hash(chunk),
            phys_start=phys[start],
            phys_end=phys[end - 1],
            norm_start=start,
            norm_end=end,
        )


def _pair_norm_offset(hit: PairHit) -> int:
    return hit.norm_start_b - hit.norm_start_a


def _can_merge_pair_hits(cur: PairHit, nxt: PairHit) -> bool:
    if cur.file_a != nxt.file_a or cur.file_b != nxt.file_b:
        return False
    # Overlap or abut in normalised (blank-free) index space — physical gaps
    # from dropped blank lines must not split a continuous clone region.
    if nxt.norm_start_a > cur.norm_end_a:
        return False
    if nxt.norm_start_b > cur.norm_end_b:
        return False
    return _pair_norm_offset(cur) == _pair_norm_offset(nxt)


def _merge_pair_hits(cur: PairHit, nxt: PairHit) -> PairHit:
    return PairHit(
        cur.file_a,
        cur.file_b,
        cur.phys_start_a,
        max(cur.phys_end_a, nxt.phys_end_a),
        cur.phys_start_b,
        max(cur.phys_end_b, nxt.phys_end_b),
        cur.norm_start_a,
        max(cur.norm_end_a, nxt.norm_end_a),
        cur.norm_start_b,
        max(cur.norm_end_b, nxt.norm_end_b),
    )


def coalesce_pair_hits(hits_a_to_b: list[PairHit]) -> list[CloneBlock]:
    """Merge overlapping/abutting windows with the same A→B line offset."""
    if not hits_a_to_b:
        return []

    sorted_hits = sorted(
        hits_a_to_b,
        key=lambda h: (h.file_a, h.file_b, h.norm_start_a, h.norm_start_b),
    )
    merged: list[tuple[PairHit, int]] = []
    cur = sorted_hits[0]
    count = 1

    for nxt in sorted_hits[1:]:
        if _can_merge_pair_hits(cur, nxt):
            cur = _merge_pair_hits(cur, nxt)
            count += 1
        else:
            merged.append((cur, count))
            cur = nxt
            count = 1
    merged.append((cur, count))

    return [
        CloneBlock(
            h.file_a,
            h.file_b,
            h.phys_start_a,
            h.phys_end_a,
            h.phys_start_b,
            h.phys_end_b,
            occurrences,
        )
        for h, occurrences in merged
    ]


@dataclass
class NearCloneResult:
    issues: list[Issue] = field(default_factory=list)
    cluster_count: int = 0
    occurrence_count: int = 0
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _LocatedHit:
    relative: str
    hit: WindowHit
    norm_chunk: tuple[str, ...]


def _exclude_globs_for(config: NearClonesConfig) -> tuple[str, ...]:
    return DEFAULT_NEAR_CLONE_EXCLUDE_GLOBS + tuple(config.exclude_globs)


def _block_sort_key(block: CloneBlock) -> tuple[int, int, str]:
    span = block.phys_end_a - block.phys_start_a
    return (-block.occurrences, -span, block.file_a)


def _issue_for_block(block: CloneBlock, *, config: NearClonesConfig) -> Issue:
    span_a = block.phys_end_a - block.phys_start_a + 1
    severity = Severity.LOW
    if block.occurrences >= config.medium_at_occurrences or span_a >= config.window_lines * 2:
        severity = Severity.MEDIUM
    return Issue(
        severity=severity,
        priority="P3",
        category="quality.near_clone",
        file=block.file_a,
        line=block.phys_start_a,
        title=f"Near-clone block: {block.file_a} ↔ {block.file_b}",
        explanation=(
            f"Similar {span_a}-line block also in {block.file_b} "
            f"(lines {block.phys_start_b}–{block.phys_end_b}); "
            f"{block.occurrences} overlapping window match(es)."
        ),
        recommendedFix=(
            "Don't repeat yourself: this block also appears nearby. "
            "A shared helper is one option when both copies are the same rule, "
            "and leaving them separate is reasonable when the similarity is accidental."
        ),
        fixTiming="if time permits",
        source="heuristic",
    )


def _index_entry_windows(
    entry: FileEntry,
    *,
    cfg: NearClonesConfig,
    excludes: tuple[str, ...],
    by_hash: dict[str, list[_LocatedHit]],
) -> None:
    if not entry.path.is_file():
        return
    suffix = Path(entry.relative).suffix.lower()
    if suffix not in CODE_SUFFIXES:
        return
    if is_mega_file_excluded(entry.relative, excludes):
        return
    try:
        text = entry.path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return
    raw_lines = text.splitlines()
    norm, phys = normalize_lines(text)
    import_mask = py_import_region_mask(raw_lines) if suffix in {".py", ".pyi"} else None
    for hit in iter_windows(norm, phys, window=cfg.window_lines, stride=cfg.stride):
        chunk = tuple(norm[hit.norm_start : hit.norm_end])
        if should_skip_window(SkipWindow(
        norm_chunk=chunk,
        phys_start=hit.phys_start,
        phys_end=hit.phys_end,
        raw_lines=raw_lines,
        suffix=suffix,
        header_n=cfg.header_comment_lines,
        import_mask=import_mask,
    )):
            continue
        by_hash.setdefault(hit.hash, []).append(_LocatedHit(entry.relative, hit, chunk))


def _ordered_pair(loc_a: _LocatedHit, loc_b: _LocatedHit) -> PairHit:
    fa, fb = loc_a.relative, loc_b.relative
    ha, hb = loc_a.hit, loc_b.hit
    if fa > fb:
        fa, fb = fb, fa
        ha, hb = hb, ha
    return PairHit(
        fa,
        fb,
        ha.phys_start,
        ha.phys_end,
        hb.phys_start,
        hb.phys_end,
        ha.norm_start,
        ha.norm_end,
        hb.norm_start,
        hb.norm_end,
    )


def _pair_hits(
    by_hash: dict[str, list[_LocatedHit]],
    *,
    min_occurrences: int,
) -> list[PairHit]:
    pair_hits: list[PairHit] = []
    for locations in by_hash.values():
        files = {loc.relative for loc in locations}
        if len(files) < min_occurrences:
            continue
        for i, loc_a in enumerate(locations):
            for loc_b in locations[i + 1 :]:
                if loc_a.relative == loc_b.relative:
                    continue
                pair_hits.append(_ordered_pair(loc_a, loc_b))
    return pair_hits


def _coalesced_blocks(pair_hits: list[PairHit]) -> list[CloneBlock]:
    grouped: dict[tuple[str, str], list[PairHit]] = {}
    for hit in pair_hits:
        grouped.setdefault((hit.file_a, hit.file_b), []).append(hit)
    blocks: list[CloneBlock] = []
    for hits in grouped.values():
        blocks.extend(coalesce_pair_hits(hits))
    return blocks


def find_near_clones(
    entries: list[FileEntry],
    *,
    config: NearClonesConfig | None = None,
) -> NearCloneResult:
    """Detect duplicate line windows across files; suppress boilerplate; dual-cap output."""
    cfg = config or NearClonesConfig()
    if not cfg.enabled:
        return NearCloneResult()

    by_hash: dict[str, list[_LocatedHit]] = {}
    excludes = _exclude_globs_for(cfg)
    for entry in entries:
        _index_entry_windows(entry, cfg=cfg, excludes=excludes, by_hash=by_hash)

    all_blocks = _coalesced_blocks(_pair_hits(by_hash, min_occurrences=cfg.min_occurrences))
    all_blocks.sort(key=_block_sort_key)

    capped_clusters = all_blocks[: cfg.max_clusters]
    cluster_count = len(capped_clusters)
    occurrence_count = sum(b.occurrences for b in capped_clusters)

    top_for_findings = all_blocks[: cfg.max_findings]
    issues = [_issue_for_block(b, config=cfg) for b in top_for_findings]

    notes: list[str] = []
    omitted = len(all_blocks) - len(top_for_findings)
    if omitted > 0:
        notes.append(f"{omitted} additional clone clusters omitted from findings")

    return NearCloneResult(
        issues=issues,
        cluster_count=cluster_count,
        occurrence_count=occurrence_count,
        notes=notes,
    )
