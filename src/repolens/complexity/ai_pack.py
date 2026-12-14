# src/repolens/complexity/ai_pack.py
"""C1 — Cap Slow Brain complexity explanations at top_n (default 5, hard max 10)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from repolens.complexity.thresholds import COGNITIVE_MEDIUM_MAX, CYCLO_MEDIUM_MAX, band_for_scores
from repolens.complexity.types import FunctionComplexity
from repolens.schema import Severity

_HARD_MAX = 10
_SLICE_CHAR_CAP = 4000


def _high_band(func: FunctionComplexity, *, cyclo_high: int, cog_high: int) -> bool:
    """True when the function is above the configured High cutoff."""
    severity = band_for_scores(
        cyclomatic=func.cyclomatic,
        cognitive=func.cognitive,
        cyclo_high=cyclo_high,
        cog_high=cog_high,
    ).severity
    return severity in {Severity.HIGH, Severity.CRITICAL}


def select_complexity_ai_targets(
    functions: Sequence[FunctionComplexity],
    *,
    top_n: int = 5,
    cyclomatic_high: int = CYCLO_MEDIUM_MAX,
    cognitive_high: int = COGNITIVE_MEDIUM_MAX,
) -> list[FunctionComplexity]:
    """High-band functions only, worst first, capped at min(top_n, 10)."""
    limit = max(0, min(int(top_n), _HARD_MAX))
    if limit == 0:
        return []
    eligible = [
        func
        for func in functions
        if _high_band(func, cyclo_high=cyclomatic_high, cog_high=cognitive_high)
    ]
    ranked = sorted(
        eligible,
        key=lambda f: (f.cognitive, f.cyclomatic, f.span_lines),
        reverse=True,
    )
    return ranked[:limit]


def _read_slice(root: Path, func: FunctionComplexity) -> str:
    path = root / func.path
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return f"# (could not read {func.path})"
    start = max(1, func.start_line)
    end = min(len(lines), max(start, func.end_line))
    chunk = "\n".join(lines[start - 1 : end])
    if len(chunk) > _SLICE_CHAR_CAP:
        chunk = chunk[:_SLICE_CHAR_CAP] + "\n# … truncated …"
    return chunk


def format_complexity_ai_section(
    root: Path,
    targets: Sequence[FunctionComplexity],
) -> str:
    """Markdown section appended to Slow Brain prompts for top-N hotspots."""
    if not targets:
        return ""
    lines: list[str] = [
        "## Complexity hotspots for AI explanation (capped)",
        "",
        "Fast Brain already computed cyclomatic and cognitive scores. "
        "**Do not invent metric scores.** For each hotspot below:",
        "- Explain why the function is hard to change/test (concrete control-flow).",
        "- Suggest a best-practice refactor with a short `codeExample` when severity "
        "is HIGH or CRITICAL.",
        "- Do not lecture on textbook theory; file/line evidence only.",
        "",
        f"Targets in this pack: {len(targets)} (hard max {_HARD_MAX}).",
        "",
    ]
    for i, func in enumerate(targets, start=1):
        lines.append(
            f"### {i}. `{func.path}:{func.start_line}` `{func.name}` "
            f"(cyclo={func.cyclomatic}, cognitive={func.cognitive})"
        )
        lines.append("```")
        lines.append(_read_slice(root, func))
        lines.append("```")
        lines.append("")
    return "\n".join(lines)
