"""Wrap each report section so a reader can collapse it."""

from __future__ import annotations

import re

_H2 = re.compile(r"<h2 ")
_OPEN = '<details class="section" open><summary>'


def _section_end(html: str, start: int, nxt: int | None) -> int:
    if nxt is not None:
        return nxt
    close = html.find("</main>", start)
    return close if close >= 0 else len(html)


def _wrap(block: str) -> str:
    heading_end = block.find("</h2>")
    if heading_end < 0:
        return block
    heading_end += len("</h2>")
    return _OPEN + block[:heading_end] + "</summary>" + block[heading_end:] + "</details>"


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
