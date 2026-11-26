"""Reject vacuous N/A claims contradicted by inventory evidence."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from repolens.inventory import FileEntry

_NA_RE = re.compile(
    r"(?:coverage:)?(?P<id>[^\s:]+)\s*:\s*N/A\s*[—\-]\s*(?P<reason>.+)$",
    re.IGNORECASE,
)

# Checklist id → path/content keywords that contradict "absent" N/A reasons.
_ABSENCE_HINTS: dict[str, tuple[str, ...]] = {
    "sec.injection": ("sql", "execute(", "cursor.execute", "shell=True", "subprocess"),
    "sec.secrets": (".env", "password", "api_key", "secret", "token"),
    "sec.auth": ("auth", "jwt", "oauth", "session", "login"),
    "rel.edge_cases": ("except", "timeout", "retry"),
    "arch.testing": ("test_", "/tests/", "pytest", "unittest"),
}


def _inventory_blob(entries: Sequence[FileEntry], *, sample: int = 80) -> str:
    parts = [e.relative.lower() for e in entries[:sample]]
    return "\n".join(parts)


_ABSENCE_TOKENS = ("no ", "none", "absent", "not present", "does not", "don't", "without")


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


def reject_false_na_claims(
    gaps: list[str],
    entries: Sequence[FileEntry],
    *,
    root: Path | None = None,
) -> list[str]:
    """Append hallucination_residual when N/A claims absence but inventory contradicts."""
    blob = _inventory_blob(entries)
    extra: list[str] = []
    for gap in gaps:
        match = _NA_RE.match(gap.strip())
        if not match:
            continue
        cid = match.group("id").strip()
        reason = match.group("reason").strip().lower()
        hints = _hints_for(cid) if _claims_absence(reason) else None
        if not hints:
            continue
        if any(hint in blob for hint in hints):
            _remember(
                extra,
                gaps,
                f"hallucination_residual:{cid}: inventory contradicts N/A ({reason[:80]})",
            )
        elif root is not None:
            residual = _path_residual(cid, hints, root)
            if residual:
                _remember(extra, gaps, residual)
    return list(gaps) + extra
