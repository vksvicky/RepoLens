"""Close a checklist question when the inventory has no matching surface."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence

from repolens.coverage_model import CoverageResult
from repolens.inventory import FileEntry
from repolens.measured_surface_table import SURFACES

_CODE_SUFFIXES = (
    ".py",
    ".pyi",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".cs",
    ".rb",
    ".php",
    ".swift",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
)

_HINT_FILES = frozenset(
    {
        "inventory.py",
        "pack_sniff.py",
        "na_truth.py",
        "measured_surface.py",
        "measured_surface_table.py",
    }
)


def _relative(entry: FileEntry) -> str:
    return entry.relative.replace("\\", "/").lower()


def inventory_blob(entries: Sequence[FileEntry]) -> str:
    """Paths and readable file text, lowercased, for a surface check."""
    parts: list[str] = []
    for entry in entries:
        relative = _relative(entry)
        parts.append(relative)
        path = entry.path
        name = relative.rsplit("/", 1)[-1]
        in_test = (
            relative.startswith("tests/")
            or "/tests/" in relative
            or name.startswith("test_")
        )
        if (
            not path.is_file()
            or not relative.endswith(_CODE_SUFFIXES)
            or in_test
            or name in _HINT_FILES
        ):
            continue
        try:
            parts.append(path.read_text(encoding="utf-8", errors="replace").lower())
        except OSError:
            logging.getLogger(__name__).debug("handled expected error", exc_info=True)
            continue
    return "\n".join(parts)


def surface_present(cid: str, blob: str, paths: Sequence[str] = ()) -> bool:
    surface = SURFACES[cid]
    if surface.path_hit is not None and any(surface.path_hit(path) for path in paths):
        return True
    if surface.regex:
        return any(re.search(needle, blob) for needle in surface.needles)
    return any(needle in blob for needle in surface.needles)


def surface_facts(entries: Sequence[FileEntry]) -> list[str]:
    """Closure facts for surfaces the inventory actually contains."""
    if not entries:
        return []
    blob = inventory_blob(entries)
    paths = [_relative(entry) for entry in entries]
    return [
        surface.present
        for cid, surface in SURFACES.items()
        if surface.present and surface_present(cid, blob, paths)
    ]


def _park_missed(coverage: CoverageResult, cid: str) -> str | None:
    reason = coverage.na.pop(cid, None) or coverage.invalid_na.pop(cid, None)
    coverage.invalid_na.pop(cid, None)
    if cid not in coverage.missed:
        coverage.missed.append(cid)
    return reason


def answer_absent_surfaces(coverage: CoverageResult, entries: object) -> dict[str, str]:
    """Mark a missed question out of scope when the inventory has no surface.

    A question the model marked out of scope is reopened when the surface is
    present; the returned map holds each reopened id and the model's reason.
    A finding that already covered the id stays covered.
    """
    if not isinstance(entries, Sequence) or isinstance(entries, (str, bytes)) or not entries:
        return {}
    blob = inventory_blob(entries)
    paths = [_relative(entry) for entry in entries]
    reopened: dict[str, str] = {}
    for cid, surface in SURFACES.items():
        listed = (
            cid in coverage.covered
            or cid in coverage.na
            or cid in coverage.missed
            or cid in coverage.invalid_na
        )
        if not listed or cid in coverage.covered:
            continue
        if surface_present(cid, blob, paths):
            if cid in coverage.na or cid in coverage.invalid_na:
                reopened[cid] = _park_missed(coverage, cid) or ""
            continue
        coverage.na.pop(cid, None)
        coverage.invalid_na.pop(cid, None)
        if cid in coverage.missed:
            coverage.missed.remove(cid)
        coverage.na[cid] = surface.absent
    return reopened
