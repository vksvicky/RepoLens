"""Wrap each report section so a reader can collapse it."""

from __future__ import annotations

import re

_H2 = re.compile(r"<h2 ")
_ARTICLE = re.compile(r'<article class="finding[^"]*"')
_OPEN = '<details class="section" open><summary>'
_BANDS = frozenset(
    {
        "p1-security",
        "p2-bugs-reliability-performance",
        "p3-architecture-quality",
    }
)


def _section_end(html: str, start: int, nxt: int | None) -> int:
    if nxt is not None:
        return nxt
    close = html.find("</main>", start)
    return close if close >= 0 else len(html)


def _issue_phrase(confirmed: int, notes: int) -> str:
    if confirmed == 0 and notes == 0:
        return "No issues"
    parts: list[str] = []
    if confirmed:
        parts.append(f"{confirmed} confirmed")
    if notes == 1:
        parts.append("1 review note")
    elif notes:
        parts.append(f"{notes} review notes")
    return " · ".join(parts)


def _band_badge(block: str, heading: str) -> str:
    match = re.search(r'id="([^"]+)"', heading)
    if match is None or match.group(1) not in _BANDS:
        return ""
    tags = _ARTICLE.findall(block)
    confirmed = sum("kind-confirmed" in tag for tag in tags)
    notes = sum("kind-note" in tag for tag in tags)
    return f'<span class="section-count">{_issue_phrase(confirmed, notes)}</span>'


def _wrap(block: str) -> str:
    heading_end = block.find("</h2>")
    if heading_end < 0:
        return block
    heading = block[:heading_end]
    heading_end += len("</h2>")
    badge = _band_badge(block, heading)
    body = block[heading_end:]
    return _OPEN + heading + "</h2>" + badge + "</summary>" + body + "</details>"


def fold_sections(html: str) -> str:
    """Put every h2 section in an open disclosure. Markdown is unchanged."""
    marks = [match.start() for match in _H2.finditer(html)]
    if not marks:
        return html
    parts = [html[: marks[0]]]
    for index, start in enumerate(marks):
        nxt = marks[index + 1] if index + 1 < len(marks) else None
        end = _section_end(html, start, nxt)
        parts.append(_wrap(html[start:end]))
    tail = _section_end(html, marks[-1], None)
    if tail < len(html):
        parts.append(html[tail:])
    return "".join(parts)
