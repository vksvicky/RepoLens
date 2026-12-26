"""Markdown-to-HTML conversion for the gate report page."""

from __future__ import annotations

import re
from html import escape

from repolens.report_brief import rank_label

_CODE = re.compile(r"`([^`]*)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![A-Za-z0-9])_(.+?)_(?![A-Za-z0-9])")
_ANCHOR = re.compile(r"\[([^\]]+)\]\(#([A-Za-z0-9-]+)\)")
_HEADING = re.compile(r"^(#{1,3}) (.+)$")
_H2 = 2
_SEV_OLD = re.compile(
    r"^### (?:\[(P[123])\] )?\[(CRITICAL|HIGH|MEDIUM|LOW)\] (.+)$"
)
_SEV_NEW = re.compile(
    r"^### (Security|Reliability|Architecture) · (Critical|High|Medium|Low) · (.+)$"
)
_NAME_TO_PRIORITY = {
    "Security": "P1",
    "Reliability": "P2",
    "Architecture": "P3",
}
_WORD_TO_SEVERITY = {
    "Critical": "CRITICAL",
    "High": "HIGH",
    "Medium": "MEDIUM",
    "Low": "LOW",
}
_H2_IDS = {
    "Security": "p1-security",
    "Reliability": "p2-bugs-reliability-performance",
    "Architecture": "p3-architecture-quality",
    "P1 — Security": "p1-security",
    "P2 — Bugs, reliability, performance": "p2-bugs-reliability-performance",
    "P3 — Architecture & quality": "p3-architecture-quality",
}
_ORDERED = re.compile(r"^\d+\. (.+)$")
_OMITTED_STEP = re.compile(r"^\d+ steps? omitted$")
_FENCE = re.compile(r"^```")
_RULE = re.compile(r"^:?-+:?$")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _format(text: str) -> str:
    """Escape plain text, then restore bold, italics, and in-page anchors."""
    pieces: list[str] = []
    cursor = 0
    for match in _ANCHOR.finditer(text):
        pieces.append(escape(text[cursor : match.start()]))
        pieces.append(f'<a href="#{match.group(2)}">{escape(match.group(1))}</a>')
        cursor = match.end()
    pieces.append(escape(text[cursor:]))
    merged = "".join(pieces)
    merged = _BOLD.sub(lambda match: f"<strong>{match.group(1)}</strong>", merged)
    return _ITALIC.sub(lambda match: f"<em>{match.group(1)}</em>", merged)


def _inline(text: str) -> str:
    pieces: list[str] = []
    cursor = 0
    for match in _CODE.finditer(text):
        pieces.append(_format(text[cursor : match.start()]))
        pieces.append(f"<code>{escape(match.group(1))}</code>")
        cursor = match.end()
    pieces.append(_format(text[cursor:]))
    return "".join(pieces)


def _heading(line: str) -> tuple[str, tuple[str, str] | None]:
    match = _HEADING.match(line)
    if match is None:
        return f"<p>{_inline(line)}</p>", None
    level = len(match.group(1))
    label = match.group(_H2)
    slug = _H2_IDS.get(label, _slug(label))
    html = f'<h{level} id="{escape(slug)}">{_inline(label)}</h{level}>'
    if level == _H2:
        return html, (slug, label)
    return html, None


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_rule(line: str) -> bool:
    return all(_RULE.match(cell.strip()) for cell in _cells(line))


def _table(lines: list[str], start: int) -> tuple[int, str]:
    rows: list[str] = []
    index = start
    while index < len(lines) and lines[index].startswith("|"):
        rows.append(lines[index])
        index += 1
    body_rows = [row for row in rows if not _is_rule(row)]
    if not body_rows:
        return index, ""
    head = "".join(f"<th>{_inline(cell)}</th>" for cell in _cells(body_rows[0]))
    body = []
    for row in body_rows[1:]:
        cells = "".join(f"<td>{_inline(cell)}</td>" for cell in _cells(row))
        body.append(f"<tr>{cells}</tr>")
    table = f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"
    return index, table


def _fence(lines: list[str], start: int) -> tuple[int, str]:
    index = start + 1
    body: list[str] = []
    while index < len(lines) and not _FENCE.match(lines[index]):
        body.append(lines[index])
        index += 1
    if index < len(lines):
        index += 1
    return index, f"<pre>{escape(chr(10).join(body))}</pre>"


def _quote(lines: list[str], start: int) -> tuple[int, str]:
    index = start
    chunks: list[str] = []
    while index < len(lines) and lines[index].startswith(">"):
        text = lines[index][1:].lstrip()
        if text != "[!NOTE]":
            chunks.append(f"<p>{_inline(text)}</p>")
        index += 1
    return index, f"<blockquote>{''.join(chunks)}</blockquote>"


def _path_trace(lines: list[str], start: int) -> tuple[int, str]:
    index = start + 1
    while index < len(lines) and not lines[index].strip():
        index += 1
    items: list[str] = []
    while index < len(lines):
        numbered = _ORDERED.match(lines[index])
        if numbered is None:
            break
        text = numbered.group(1).strip()
        if _OMITTED_STEP.fullmatch(text):
            items.append(f'<li class="omit">{escape(text)}</li>')
        else:
            items.append(f"<li>{_inline(text)}</li>")
        index += 1
    if not items:
        return start, ""
    return index, (
        '<p><strong>Path</strong></p>'
        f'<ol class="trace">{"".join(items)}</ol>'
    )


def _list(lines: list[str], start: int) -> tuple[int, str]:
    ordered = _ORDERED.match(lines[start]) is not None
    items: list[str] = []
    index = start
    while index < len(lines):
        numbered = _ORDERED.match(lines[index])
        if numbered:
            items.append(f"<li>{_inline(numbered.group(1))}</li>")
            index += 1
            continue
        if lines[index].startswith("- "):
            items.append(f"<li>{_inline(lines[index][2:])}</li>")
            index += 1
            continue
        break
    tag = "ol" if ordered else "ul"
    return index, f"<{tag}>{''.join(items)}</{tag}>"


def _finding_match(line: str) -> tuple[str | None, str, str] | None:
    old = _SEV_OLD.match(line)
    if old:
        priority, severity, title = old.groups()
        return priority, severity, title
    new = _SEV_NEW.match(line)
    if new is None:
        return None
    band, word, title = new.groups()
    return _NAME_TO_PRIORITY[band], _WORD_TO_SEVERITY[word], title


def _finding_tags(priority: str | None, severity: str, label: str) -> str:
    areas = {
        "P1": ("Security", "p1-security"),
        "P2": ("Reliability", "p2-bugs-reliability-performance"),
        "P3": ("Architecture", "p3-architecture-quality"),
    }
    name, slug = areas.get(priority or "", ("", "tags"))
    area_tag = ""
    if name and priority:
        area_tag = f'<a class="key {priority.lower()}" href="#{slug}">{escape(name)}</a> '
    return (
        f'<p class="tags">{area_tag}'
        f'<a class="key sev-{severity.lower()}" href="#{slug}">{escape(label)}</a></p>'
    )


def _finding(lines: list[str], start: int) -> tuple[int, str]:
    match = _finding_match(lines[start])
    assert match is not None
    index = start + 1
    inner: list[str] = []
    fenced = False
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and (
            line.startswith("#") or line in {"**Confirmed**", "**Review notes**"}
        ):
            break
        inner.append(line)
        index += 1
    body = _markdown_to_html("\n".join(inner))
    priority, severity, title = match
    pri = f" pri-{priority.lower()}" if priority else ""
    kind = (
        "kind-note"
        if any("· Review note" in line or line == "- **Kind:** Review note" for line in inner)
        else "kind-confirmed"
    )
    kind_label = "Review note" if kind == "kind-note" else "Confirmed"
    rank = rank_label(severity, kind)
    tags = _finding_tags(priority, severity, rank)
    return index, (
        f'<article class="finding sev-{severity.lower()}{pri} {kind}">'
        f'{tags}<p class="kind {kind}">{kind_label}</p>'
        f"<p class=\"sev\">{escape(rank)}</p>"
        f"<h3>{_inline(title)}</h3>{body}</article>"
    )


def _take_markdown_block(
    lines: list[str],
    index: int,
    parts: list[str],
    contents: list[tuple[str, str]],
) -> int:
    line = lines[index]
    block = ""
    if _finding_match(line):
        index, block = _finding(lines, index)
    elif line.startswith("```"):
        index, block = _fence(lines, index)
    elif line.startswith("|"):
        index, block = _table(lines, index)
    elif line.startswith(">"):
        index, block = _quote(lines, index)
    elif line.startswith("#"):
        block, item = _heading(line)
        if item is not None:
            contents.append(item)
        index += 1
    elif line == "- **Path:**":
        next_index, block = _path_trace(lines, index)
        if block:
            parts.append(block)
            return next_index
        index, block = _list(lines, index)
    elif line.startswith("- ") or _ORDERED.match(line):
        index, block = _list(lines, index)
    elif not line.strip():
        return index + 1
    else:
        block = f"<p>{_inline(line)}</p>"
        index += 1
    if block:
        parts.append(block)
    return index


def _markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    parts: list[str] = []
    contents: list[tuple[str, str]] = []
    index = 0
    while index < len(lines):
        index = _take_markdown_block(lines, index, parts, contents)
    if not contents:
        return "".join(parts)
    items = "".join(
        f'<li><a href="#{escape(slug)}">{escape(label)}</a></li>' for slug, label in contents
    )
    return (
        f'<nav class="contents"><p>Contents</p><ol>{items}</ol></nav>'
        f"<main>{''.join(parts)}</main>"
    )
