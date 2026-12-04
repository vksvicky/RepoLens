"""Quick-win versus structural rows for Plan to fix."""

from __future__ import annotations

from collections.abc import Sequence

from repolens.schema import Issue

_STRUCTURAL_CATEGORIES = frozenset(
    {
        "heuristic.mega_file",
        "heuristic.sibling_duplication",
        "graph.cycle",
        "arch.structure_size",
    }
)


def is_structural(issue: Issue) -> bool:
    """A mega-file, clone, cycle, or layer breach is structural work."""
    if issue.title.startswith("High complexity:"):
        return False
    return issue.category in _STRUCTURAL_CATEGORIES


def _issue_line(index: int, issue: Issue) -> str:
    return (
        f"{index}. **{issue.title}** (`{issue.file}:{issue.line}`) — "
        f"{issue.recommendedFix}"
    )


def render_plan_tiers(
    immediate: Sequence[Issue],
    hotspots: Sequence[object],
) -> list[str]:
    """Headings only. No hour estimates."""
    quick = [issue for issue in immediate if not is_structural(issue)]
    structural = [issue for issue in immediate if is_structural(issue)]
    lines: list[str] = []
    if quick:
        lines.append("Quick wins:")
        lines.append("")
        lines.extend(_issue_line(index, issue) for index, issue in enumerate(quick, start=1))
        lines.append("")
    if structural:
        lines.append("Structural:")
        lines.append("")
        lines.extend(
            _issue_line(index, issue) for index, issue in enumerate(structural, start=1)
        )
        lines.append("")
    if hotspots:
        lines.append("Complexity to simplify:")
        lines.append("")
        for index, row in enumerate(hotspots, start=1):
            lines.append(
                f"{index}. `{row.function}` (`{row.file}:{row.line}`) — "
                f"cyclomatic {row.cyclomatic}, cognitive {row.cognitive}. "
                "Extract helpers or replace deep conditionals with early returns, "
                "then re-measure."
            )
        lines.append("")
    if not quick and not structural and not hotspots:
        lines.extend(["_No immediate-priority findings._", ""])
    return lines
