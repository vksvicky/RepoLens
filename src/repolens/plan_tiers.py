"""Timing groups for Plan to fix."""

from __future__ import annotations

import re
from collections.abc import Sequence

from repolens.schema import Issue, Severity

_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")


def _plain_links(text: str) -> str:
    """JSON audience lines keep the words and drop the Markdown link syntax."""
    return _LINK.sub(r"\1", text)


def audience_fix_phrase(blocking: int, named: int, where: str) -> str:
    """Name blockers as launch work, and Medium or Low as non-blocking."""
    if blocking > 0:
        noun = "fix" if blocking == 1 else "fixes"
        return f"{blocking} confirmed {noun} before launch{where}"
    if named == 0:
        return "0 confirmed items"
    noun = "item" if named == 1 else "items"
    verb = "does not" if named == 1 else "do not"
    return f"{named} confirmed {noun}{where}, which {verb} fail the release"


def _plan_bucket(issue: Issue) -> str:
    """Critical and High fail the release. Medium and Low do not."""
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
