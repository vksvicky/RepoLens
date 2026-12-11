"""Reject vacuous N/A claims contradicted by inventory evidence."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from pathlib import Path

from repolens.coverage_model import CoverageResult
from repolens.inventory import FileEntry

_NA_RE = re.compile(
    r"(?:coverage:)?(?P<id>[^\s:]+)\s*:\s*N/A\s*[—\-]\s*(?P<reason>.+)$",
    re.IGNORECASE,
)
_CLEAN_BILL = re.compile(r"no evidence of\b.{0,80}\bvulnerabilit", re.IGNORECASE)

_LICENSE_NAMES = frozenset(
    {
        "license",
        "license.md",
        "license.txt",
        "license.rst",
        "copying",
        "copying.md",
        "copying.txt",
    }
)
_README_NAMES = frozenset({"readme", "readme.md", "readme.rst", "readme.txt"})
_CONFIG_NAMES = frozenset(
    {"pyproject.toml", "config.py", ".env.example", ".repolens.toml"}
)
_BUILD_NAMES = frozenset({"pyproject.toml", "setup.py", "setup.cfg"})
_ACTION_NAMES = frozenset({"action.yml", "action.yaml"})

# Checklist id → path/content keywords that contradict "absent" N/A reasons.
_ABSENCE_HINTS: dict[str, tuple[str, ...]] = {
    "sec.injection": ("sql", "execute(", "cursor.execute", "shell=True", "subprocess"),
    "sec.secrets": (".env", "password", "api_key", "secret", "token"),
    "sec.auth": ("auth", "jwt", "oauth", "session", "login"),
    "rel.edge_cases": ("except", "timeout", "retry"),
    "arch.testing": ("test_", "/tests/", "pytest", "unittest"),
}

_ABSENCE_TOKENS = ("no ", "none", "absent", "not present", "does not", "don't", "without")


def _paths(entries: Sequence[FileEntry]) -> list[str]:
    return [entry.relative.replace("\\", "/").lower() for entry in entries]


def _base(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _named(paths: Sequence[str], names: frozenset[str]) -> bool:
    return any(_base(path) in names for path in paths)


def _is_docker(path: str) -> bool:
    name = _base(path)
    return name == "dockerfile" or name.startswith("dockerfile.")


def _has_iac(paths: Sequence[str]) -> bool:
    if any(path.startswith(".github/workflows/") for path in paths):
        return True
    if any(_is_docker(path) for path in paths):
        return True
    if _named(paths, _ACTION_NAMES):
        return True
    return any(path.endswith(".tf") for path in paths)


def _has_docs(paths: Sequence[str]) -> bool:
    if _named(paths, _README_NAMES):
        return True
    return any(path == "docs" or path.startswith("docs/") for path in paths)


def _inventory_rejects(paths: Sequence[str]) -> set[str]:
    """Checklist ids a path in the inventory already proves are in scope."""
    rejected: set[str] = set()
    if _named(paths, _LICENSE_NAMES):
        rejected.add("arch.licensing")
    if _has_docs(paths):
        rejected.add("arch.documentation")
    if _has_iac(paths):
        rejected.update(("arch.iac_cloud", "sec.build_release"))
    if _named(paths, _BUILD_NAMES):
        rejected.add("sec.build_release")
    if _named(paths, _CONFIG_NAMES):
        rejected.add("sec.config_env")
    return rejected


def _claims_absence(reason: str) -> bool:
    return any(token in reason for token in _ABSENCE_TOKENS)


def _hints_for(cid: str) -> tuple[str, ...] | None:
    hints = _ABSENCE_HINTS.get(cid)
    if hints:
        return hints
    for key, values in _ABSENCE_HINTS.items():
        if cid.startswith(key) or key.startswith(cid):
            return values
    return None


def _remember(extra: list[str], gaps: list[str], residual: str) -> None:
    if residual not in gaps and residual not in extra:
        extra.append(residual)


def _path_residual(cid: str, hints: tuple[str, ...], root: Path) -> str | None:
    for hint in hints:
        if ("/" in hint or hint.startswith(".")) and (root / hint.lstrip("./")).exists():
            return f"hallucination_residual:{cid}: path {hint} exists"
    return None


def _hint_hit(cid: str, reason: str, blob: str, root: Path | None) -> bool:
    hints = _hints_for(cid) if _claims_absence(reason) else None
    if not hints:
        return False
    if any(hint in blob for hint in hints):
        return True
    return root is not None and _path_residual(cid, hints, root) is not None


def _residual(cid: str, reason: str, note: str) -> str:
    return f"hallucination_residual:{cid}: {note} ({reason.lower()[:80]})"


INVENTORY_CONTRADICTION = "Inventory contradicts N/A."
CLEAN_BILL_NOT_SCOPE = "A clean bill is not out of scope."


def open_reason_for(cid: str, gaps: Iterable[str]) -> str | None:
    """The sentence an open row uses when a residual rejected this id."""
    prefix = f"hallucination_residual:{cid}:"
    for gap in gaps:
        text = gap.strip()
        if not text.startswith(prefix):
            continue
        if "inventory contradicts N/A" in text:
            return INVENTORY_CONTRADICTION
        if "clean-bill phrasing is not out of scope" in text:
            return CLEAN_BILL_NOT_SCOPE
    return None


def _contradicted_ids(gaps: Iterable[str]) -> list[str]:
    found: list[str] = []
    for gap in gaps:
        text = gap.strip()
        if not text.startswith("hallucination_residual:"):
            continue
        parts = text.split(":", 2)
        if len(parts) < 3 or open_reason_for(parts[1].strip(), [text]) is None:
            continue
        cid = parts[1].strip()
        if cid not in found:
            found.append(cid)
    return found


def evict_contradicted_na(coverage: CoverageResult, gaps: Iterable[str]) -> CoverageResult:
    """A residual means the id is open, not out of scope."""
    ids = _contradicted_ids(gaps)
    if not ids:
        return coverage
    na = dict(coverage.na)
    invalid = dict(coverage.invalid_na)
    missed = list(coverage.missed)
    covered = set(coverage.covered)
    changed = False
    for cid in ids:
        parked = cid in na or cid in invalid
        if cid in covered or not parked:
            continue
        na.pop(cid, None)
        invalid.pop(cid, None)
        if cid not in missed:
            missed.append(cid)
        changed = True
    if not changed:
        return coverage
    return CoverageResult(
        covered=list(coverage.covered),
        covered_notes=dict(coverage.covered_notes),
        na=na,
        missed=missed,
        invalid_na=invalid,
    )


def reject_false_na_claims(
    gaps: list[str],
    entries: Sequence[FileEntry],
    *,
    root: Path | None = None,
) -> list[str]:
    """Drop an N/A the inventory contradicts. Keep a residual for the audit trail."""
    paths = _paths(entries)
    rejected = _inventory_rejects(paths)
    blob = "\n".join(paths)
    kept: list[str] = []
    extra: list[str] = []
    for gap in gaps:
        match = _NA_RE.match(gap.strip())
        if not match:
            kept.append(gap)
            continue
        cid = match.group("id").strip()
        reason = match.group("reason").strip()
        if _CLEAN_BILL.search(reason):
            note = "clean-bill phrasing is not out of scope"
            _remember(extra, kept, _residual(cid, reason, note))
            continue
        if cid in rejected or _hint_hit(cid, reason.lower(), blob, root):
            _remember(extra, kept, _residual(cid, reason, "inventory contradicts N/A"))
            continue
        kept.append(gap)
    return kept + extra
