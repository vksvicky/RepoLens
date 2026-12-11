"""Timing groups for Plan to fix."""

from __future__ import annotations

from collections.abc import Sequence

from repolens.schema import Issue, Severity

_BEFORE_LAUNCH = frozenset({"immediately", "before launch"})
_IF_TIME = frozenset({"after launch", "if time permits"})


def _plan_bucket(issue: Issue) -> str:
    """Same split Plan to fix uses: before launch, or later."""
    timing = issue.fixTiming
    if timing in _BEFORE_LAUNCH:
        return "before"
    if timing in _IF_TIME:
        return "later"
    if issue.severity in {Severity.CRITICAL, Severity.HIGH}:
        return "before"
    return "later"


def _issue_line(index: int, issue: Issue) -> str:
    return (
        f"{index}. **{issue.title}** (`{issue.file}:{issue.line}`) — "
        f"{issue.recommendedFix}"
    )


def _numbered(heading: str, rows: Sequence[str]) -> list[str]:
    if not rows:
        return []
    return [heading, "", *rows, ""]


def render_plan_tiers(
    before_launch: Sequence[Issue],
    if_time: Sequence[Issue],
    hotspots: Sequence[object],
) -> list[str]:
    """Headings only. No hour estimates."""
    lines = _numbered(
        "### Fix before launch",
        [_issue_line(index, issue) for index, issue in enumerate(before_launch, start=1)],
    )
    lines.extend(
        _numbered(
            "### If time permits",
            [_issue_line(index, issue) for index, issue in enumerate(if_time, start=1)],
        )
    )
    hotspot_rows = [
        (
            f"{index}. `{row.function}` (`{row.file}:{row.line}`) — "
            f"cyclomatic {row.cyclomatic}, cognitive {row.cognitive}. "
            "Extract helpers or replace deep conditionals with early returns, "
            "then re-measure."
        )
        for index, row in enumerate(hotspots, start=1)
    ]
    lines.extend(_numbered("### Complexity to simplify", hotspot_rows))
    if not lines:
        return ["_No confirmed fixes and no complexity rows._", ""]
    return lines
