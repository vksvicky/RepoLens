"""Self-contained HTML for the full gate report. No pandoc. No network."""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

from repolens.graph.change_svg import change_figures, cycle_figure
from repolens.report import render_markdown
from repolens.report_brief import rank_label
from repolens.report_charts import complexity_figure, coverage_figure
from repolens.report_html_cards import (
    _splice_diagrams,
    collect_explanations,
    flow_bar,
    fold_reference_lists,
    fold_review_notes,
)
from repolens.report_html_sections import fold_sections

__all__ = ["collect_explanations", "render_full_report_html", "write_full_report_html"]
from repolens.schema import FindingReport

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


def _source_markdown(report: FindingReport, markdown: str | None) -> str:
    if markdown and "## Gate verdict" in markdown:
        return markdown
    return render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")



def _ensure_explanations(_report: FindingReport, explanations: str | None) -> str | None:
    return explanations


_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>RepoLens gate report</title>
<style>
:root { color-scheme: light dark; }
body { font-family: system-ui, sans-serif; line-height: 1.5; margin: 0;
       display: grid; grid-template-columns: 17rem minmax(0, 1fr); }
nav.contents { position: sticky; top: 0; height: 100vh; overflow: auto;
               padding: 1.25rem 1rem 2rem; border-right: 1px solid #ccc;
               background: Canvas; }
main { margin: 2rem 2rem 3rem; max-width: 64rem; }
a.key { text-decoration: none; }
h1, h2 { font-family: system-ui, sans-serif; }
h1 { margin: 0 0 1rem; }
h2 { border-bottom: 1px solid #ccc; margin-top: 2.4rem; padding-bottom: 0.3rem; }
details.section > summary { cursor: pointer; }
details.section > summary h2 { display: inline; margin: 0; border-bottom: none; }
details.section > summary .section-count { margin-left: 0.6rem; color: CanvasText;
                                       font-size: 0.85rem; }
h2#p1-security { box-shadow: inset 8px 0 0 #b00020; padding-left: 0.8rem; }
h2#p2-bugs-reliability-performance { box-shadow: inset 8px 0 0 #c45c00; padding-left: 0.8rem; }
h2#p3-architecture-quality { box-shadow: inset 8px 0 0 #1d4e89; padding-left: 0.8rem; }
p.legend { display: flex; flex-wrap: wrap; gap: 0.5rem 0.8rem; align-items: center; }
a.key { color: #fff; border-radius: 999px; padding: 0.15rem 0.6rem;
         font-size: 0.8rem; font-weight: 700; }
a.key.p1 { background: #b00020; }
a.key.p2 { background: #c45c00; }
a.key.p3 { background: #1d4e89; }
a.key.sev-critical { background: #b00020; }
a.key.sev-high { background: #c45c00; }
a.key.sev-medium { background: #8a6a00; }
a.key.sev-low { background: #2f6f4e; }
article.pri-p1 { background: color-mix(in srgb, #b00020 12%, transparent); }
article.pri-p2 { background: color-mix(in srgb, #c45c00 12%, transparent); }
article.pri-p3 { background: color-mix(in srgb, #1d4e89 12%, transparent); }
nav ol { padding-left: 1.2rem; margin: 0.4rem 0 0; }
nav.contents li { margin: 0.4rem 0; }
p.tags { display: flex; flex-wrap: wrap; gap: 0.45rem; margin: 0.9rem 0 0.5rem; }
article.finding h3, article.explain h3 { margin: 0.4rem 0 0.7rem; }
article.finding ul, article.explain ul { margin: 0.4rem 0 0.6rem; padding-left: 1.25rem; }
article.finding li, article.explain li { margin: 0.35rem 0; }
article.finding ol.trace { list-style: none; margin: 0.35rem 0 0.8rem; padding: 0; }
article.finding ol.trace li { margin: 0; padding: 0.12rem 0 0.12rem 0.7rem;
                              border-left: 3px solid #64748b; font-size: 0.92rem; }
article.finding ol.trace li.omit { border-left-style: dashed; font-style: italic; }
article.finding pre, article.explain pre { margin: 0.9rem 0 0.4rem; }
main p { margin: 0.75rem 0; }
table { border-collapse: collapse; width: 100%; margin: 1.1rem 0; }
th, td { border-bottom: 1px solid #ccc; text-align: left; vertical-align: top;
         padding: 0.45rem 0.6rem; }
blockquote { border-left: 3px solid #888; margin: 1rem 0; padding-left: 1rem; }
p.kind { display: inline-block; margin: 0.4rem 0 0; border-radius: 999px;
         padding: 0.1rem 0.55rem; font-size: 0.75rem; font-weight: 700; }
p.kind-confirmed { background: #1d4e89; color: #fff; }
p.kind-note { background: transparent; color: CanvasText; border: 1px solid #c8c2b8; }
article.finding { border: 1px solid #ccc; border-left-width: 8px; border-radius: 6px;
                  padding: 0.4rem 1.1rem 1rem; margin: 1.25rem 0; }
article.sev-critical { border-left-color: #b00020; }
article.sev-high { border-left-color: #c45c00; }
article.sev-medium { border-left-color: #9a7b00; }
article.sev-low { border-left-color: #2f6f4e; }
p.sev { display: inline-block; color: #fff; border-radius: 999px;
        padding: 0.1rem 0.6rem; font-size: 0.8rem; font-weight: 700; margin: 0.6rem 0; }
article.sev-critical p.sev { background: #b00020; }
article.sev-high p.sev { background: #c45c00; }
article.sev-medium p.sev { background: #8a6a00; }
article.sev-low p.sev { background: #2f6f4e; }
article.pri-p1 { border-left-color: #b00020; }
article.pri-p2 { border-left-color: #c45c00; }
article.pri-p3 { border-left-color: #1d4e89; }
article.kind-confirmed { border-left-style: solid; }
article.kind-note { border-left-style: dashed; }
article.explain { border: 1px solid #ccc; border-radius: 8px; padding: 0.4rem 1.1rem 1.1rem;
                  margin: 1.6rem 0; }
details.more, article.finding details { margin: 1rem 0; }
details summary { font-weight: 700; cursor: pointer; }
figure.flow { margin: 1rem 0 1.25rem; }
figure.chart { margin: 0.4rem 0 0.8rem; }
figure.chart svg { width: 100%; max-width: 40rem; height: auto; display: block; }
figure.chart.complexity-bars { overflow-x: auto; }
figure.chart.complexity-bars svg { max-width: 100%; }
figure.chart figcaption { margin: 0 0 0.3rem; }
figure.change-impact, figure.cycle-cut { margin: 1rem 0 1.25rem; overflow-x: auto; }
figure.cycle-cut figcaption { font-weight: 700; margin-bottom: 0.35rem; }
figure.change-impact svg, figure.cycle-cut svg { display: block; max-width: none; height: auto; }
figure.flow svg { width: 100%; height: auto; max-width: 46rem; display: block; }
figure.flow text { font-family: system-ui, sans-serif; }
.compare { display: grid; grid-template-columns: 1fr 1fr; gap: 1.25rem; }
.pane h4 { margin: 0 0 0.5rem; }
.pane.current pre { border-top: 4px solid #6b2d3c; }
.pane.recommended pre { border-top: 4px solid #1f6b45; }
pre, code { font-family: ui-monospace, monospace; }
pre { white-space: pre-wrap; background: color-mix(in srgb, Canvas 92%, CanvasText);
      padding: 0.75rem; }
@media (max-width: 800px) {
  body { display: block; }
  nav.contents { position: static; height: auto; border-right: 0; border-bottom: 1px solid #ccc; }
  main { margin: 1rem; }
  .compare { grid-template-columns: 1fr; }
}
@media print { body { display: block; } main { margin: 1rem; } nav.contents { display: none; } }
</style></head><body>
__BODY__
</body></html>
"""


def _draw_charts(body: str, report: FindingReport) -> str:
    coverage = coverage_figure(report)
    if coverage and "Checklist coverage" in body:
        start = body.find("Checklist coverage")
        end = body.find("</p>", start)
        if end >= 0:
            end += len("</p>")
            body = body[:end] + coverage + body[end:]
    complexity = complexity_figure(report)
    marker = 'id="highest-cognitive-scores"'
    start = body.find(marker)
    if complexity and start >= 0:
        end = body.find("</h3>", start)
        if end >= 0:
            end += len("</h3>")
            body = body[:end] + complexity + body[end:]
    return body


def _draw_change_impact(body: str, report: FindingReport) -> str:
    block = report.whatBreaks
    if not isinstance(block, dict):
        return body
    figures = change_figures(block, report.issues)
    if not figures:
        return body
    start = body.find('id="what-breaks"')
    callers = body.find('id="callers"', start if start >= 0 else 0)
    if start < 0 or callers < 0:
        return body
    heading = body.rfind("<h3", start, callers)
    if heading < 0:
        return body
    return body[:heading] + figures + body[heading:]


def _draw_cycle(body: str, report: FindingReport) -> str:
    cut = report.cycleCut
    if not isinstance(cut, dict) or not cut.get("edges"):
        return body
    figure = cycle_figure(cut)
    sentence = (
        "<p>One candidate cut. The architecture still chooses which edge to break.</p>"
    )
    if sentence in body:
        return body.replace(sentence, figure, 1)
    start = body.find('id="module-dependencies"')
    if start < 0:
        return body + figure
    nxt = body.find("<h2 ", start + 1)
    if nxt < 0:
        return body + figure
    return body[:nxt] + figure + body[nxt:]


def _draw_butterflies(body: str, report: FindingReport) -> str:
    from repolens.graph.change_svg import butterfly_figure

    cursor = 0
    for issue in report.issues:
        if issue.butterfly is None:
            continue
        figure = butterfly_figure(issue.butterfly)
        if not figure:
            continue
        at = body.find("<strong>Callers:</strong>", cursor)
        if at < 0:
            at = body.find("<strong>Callees:</strong>", cursor)
        if at < 0:
            continue
        body = body[:at] + figure + body[at:]
        cursor = at + len(figure)
    return body


def render_full_report_html(
    report: FindingReport,
    *,
    markdown: str | None = None,
    explanations: str | None = None,
) -> str:
    """One HTML document for the full gate report. The style is embedded."""
    source = _source_markdown(report, markdown)
    body = _draw_charts(
        _draw_cycle(_draw_change_impact(_markdown_to_html(source), report), report),
        report,
    )
    body = _draw_butterflies(body, report)
    body = fold_review_notes(fold_reference_lists(_splice_diagrams(body, report)), report)
    bar = flow_bar(body)
    if bar and "<main>" in body:
        body = body.replace("<main>", f"<main>{bar}", 1)
        body = body.replace(
            "<ol>",
            '<ol><li><a href="#flow">Flow</a></li>',
            1,
        )
    elif bar:
        body = f"{bar}{body}"
    explanations = _ensure_explanations(report, explanations)
    if explanations:
        item = '<li><a href="#explanations">Explanations</a></li>'
        if "</ol></nav>" in body:
            body = body.replace("</ol></nav>", f"{item}</ol></nav>", 1)
        body = body.replace("</main>", f"{explanations}</main>", 1)
    return _PAGE.replace("__BODY__", fold_sections(body))


def write_full_report_html(
    report: FindingReport,
    dest: Path,
    *,
    markdown: str | None = None,
    explanations: str | None = None,
) -> Path:
    """Write the full gate report to ``dest``."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        render_full_report_html(report, markdown=markdown, explanations=explanations),
        encoding="utf-8",
    )
    return dest
