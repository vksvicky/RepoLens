"""Self-contained HTML for the full gate report. No pandoc. No network."""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

from repolens.report import render_markdown
from repolens.schema import FindingReport, Issue

_CODE = re.compile(r"`([^`]*)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![A-Za-z0-9])_(.+?)_(?![A-Za-z0-9])")
_ANCHOR = re.compile(r"\[([^\]]+)\]\(#([A-Za-z0-9-]+)\)")
_HEADING = re.compile(r"^(#{1,3}) (.+)$")
_H2 = 2
_SNIPPET_LINES = 40
_BOARD_W = 688
_NODE_W = 640
_NODE_X = 24
_TEXT_X = 44
_MID_X = 344
_LINE = 18
_CHARS = 64
_LABEL = 180
_TOP = 16
_ARROW = 36
_SEV = re.compile(
    r"^### (?:\[(P[123])\] )?\[(CRITICAL|HIGH|MEDIUM|LOW)\] (.+)$"
)
_LEGEND = (
    '<p class="legend">'
    '<a class="key p1" href="#p1-security">P1 Security</a> '
    '<a class="key p2" href="#p2-bugs-reliability-performance">P2 Reliability</a> '
    '<a class="key p3" href="#p3-architecture-quality">P3 Architecture</a> '
    '<a class="key sev-critical" href="#p1-security">Critical</a> '
    '<a class="key sev-high" href="#p1-security">High</a> '
    '<a class="key sev-medium" href="#p3-architecture-quality">Medium</a> '
    '<a class="key sev-low" href="#p3-architecture-quality">Low</a>'
    "</p>"
)
_TAG_SECTION = (
    '<section id="tags"><h2>Tags</h2>'
    "<p>Click a tag to open that part of the report. "
    "Security, Reliability, and Architecture are the P1, P2, and P3 sections. "
    "Critical and High on a confirmed item can fail the release gate.</p>"
    f"{_LEGEND}</section>"
)
_ORDERED = re.compile(r"^\d+\. (.+)$")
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
    slug = _slug(label)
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


def _finding_tags(priority: str | None, severity: str) -> str:
    areas = {
        "P1": ("P1 Security", "p1-security"),
        "P2": ("P2 Reliability", "p2-bugs-reliability-performance"),
        "P3": ("P3 Architecture", "p3-architecture-quality"),
    }
    name, slug = areas.get(priority or "", ("", "tags"))
    area_tag = ""
    if name and priority:
        area_tag = f'<a class="key {priority.lower()}" href="#{slug}">{escape(name)}</a> '
    return (
        f'<p class="tags">{area_tag}'
        f'<a class="key sev-{severity.lower()}" href="#{slug}">{escape(severity)}</a></p>'
    )


def _finding(lines: list[str], start: int) -> tuple[int, str]:
    match = _SEV.match(lines[start])
    assert match is not None
    index = start + 1
    inner: list[str] = []
    fenced = False
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("#"):
            break
        inner.append(line)
        index += 1
    body = _markdown_to_html("\n".join(inner))
    priority = match.group(1)
    severity = match.group(2)
    pri = f" pri-{priority.lower()}" if priority else ""
    tags = _finding_tags(priority, severity)
    return index, (
        f'<article class="finding sev-{severity.lower()}{pri}">'
        f"{tags}<p class=\"sev\">{escape(severity)}</p>"
        f"<h3>{_inline(match.group(3))}</h3>{body}</article>"
    )


def _markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    parts: list[str] = []
    contents: list[tuple[str, str]] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if _SEV.match(line):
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
        elif line.startswith("- ") or _ORDERED.match(line):
            index, block = _list(lines, index)
        elif not line.strip():
            index += 1
            continue
        else:
            block = f"<p>{_inline(line)}</p>"
            index += 1
        if block:
            parts.append(block)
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


def _issue_file(root: Path, relative: str) -> Path | None:
    candidate = Path(relative)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root.resolve()):
        return None
    if not resolved.is_file():
        return None
    return resolved


def _window(lines: list[str], line: int) -> str:
    if not lines:
        return ""
    index = min(max(line - 1, 0), len(lines) - 1)
    start = index
    for cursor in range(index, max(-1, index - _SNIPPET_LINES), -1):
        if lines[cursor].lstrip().startswith(("def ", "class ")):
            start = cursor
            break
    end = min(len(lines), start + _SNIPPET_LINES)
    return "\n".join(lines[start:end])


def _current_code(root: Path | None, issue: Issue) -> str | None:
    if root is None or not issue.file:
        return None
    path = _issue_file(root, issue.file)
    if path is None:
        return None
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return _window(lines, issue.line)


def _same_text(left: str, right: str) -> bool:
    return " ".join(left.split()) == " ".join(right.split())


def _pane(kind: str, title: str, body: str) -> str:
    return f'<section class="pane {kind}"><h4>{escape(title)}</h4>{body}</section>'


def _code_pane(kind: str, title: str, code: str) -> str:
    return _pane(kind, title, f"<pre>{escape(code)}</pre>")


def _clip(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[: limit - 1] + "…"


def _lead_line(code: str | None, missing: str) -> str:
    if not code or not code.strip():
        return missing
    for line in code.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return stripped
    return missing


def _wrap_lines(text: str) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = word if not current else f"{current} {word}"
        if len(trial) <= _CHARS:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or ["—"]


def _flow_node(top: int, heading: str, body: str, fill: str) -> tuple[str, int]:
    lines = [heading, *_wrap_lines(body)]
    height = 28 + _LINE * len(lines)
    cursor = top + 26
    texts: list[str] = []
    for line in lines:
        texts.append(
            f'<text x="{_TEXT_X}" y="{cursor}" fill="#fff" font-size="14">'
            f"{escape(line)}</text>"
        )
        cursor += _LINE
    block = (
        f'<rect x="{_NODE_X}" y="{top}" width="{_NODE_W}" height="{height}" '
        f'rx="12" fill="{fill}"/>' + "".join(texts)
    )
    return block, height


def _arrow(top: int) -> str:
    tip = top + 28
    shaft = top + 18
    wing = top + 16
    return (
        f'<line x1="{_MID_X}" y1="{top}" x2="{_MID_X}" y2="{shaft}" '
        'stroke="CanvasText" stroke-width="2"/>'
        f'<polygon points="{_MID_X},{tip} 336,{wing} 352,{wing}" fill="CanvasText"/>'
    )


def _story(issue: Issue, recommended: str) -> tuple[str, str, str]:
    where = f"{issue.file}:{issue.line}" if issue.line else (issue.file or "unknown")
    happening = _clip(f"{issue.title} ({where})", _LABEL)
    why = _clip(issue.impact or issue.explanation or "See the finding", _LABEL)
    change = _clip(
        issue.recommendedFix or _lead_line(recommended, "See the recommended change"),
        _LABEL,
    )
    return happening, why, change


def _explain_diagram(issue: Issue, _current: str | None, recommended: str) -> str:
    happening, why, change = _story(issue, recommended)
    parts: list[str] = []
    top = _TOP
    steps = (
        ("What is happening", happening, "#6b2d3c"),
        ("Why it matters", why, "#8a6a00"),
        ("What to do", change, "#1f6b45"),
    )
    for heading, body, fill in steps:
        if parts:
            parts.append(_arrow(top))
            top += _ARROW
        block, height = _flow_node(top, heading, body, fill)
        parts.append(block)
        top += height
    picture = (
        f'<svg viewBox="0 0 {_BOARD_W} {top + _TOP}" role="img">'
        f"<title>{escape(issue.title)}</title>{''.join(parts)}</svg>"
    )
    return f'<figure class="flow">{picture}</figure>'


def _compare(issue: Issue, current: str | None, recommended: str) -> str:
    recommended = recommended.strip("\n")
    diagram = _explain_diagram(issue, current, recommended)
    if current and recommended and _same_text(current, recommended):
        note = (
            "<p>The model quoted this current code. "
            "The recommended change is the text above.</p>"
        )
        return diagram + _pane("current", "Current", f"<pre>{escape(current)}</pre>{note}")
    current_body = (
        f"<pre>{escape(current)}</pre>"
        if current
        else "<p>The current file was not in the reviewed tree.</p>"
    )
    recommended_body = (
        f"<pre>{escape(recommended)}</pre>"
        if recommended
        else "<p>This issue has no code example.</p>"
    )
    return (
        f"{diagram}<div class=\"compare\">"
        f"{_pane('current', 'Current', current_body)}"
        f"{_pane('recommended', 'Recommended', recommended_body)}"
        "</div>"
    )


def _local_explanation(issue: Issue, *, root: Path | None) -> str:
    where = f"{issue.file}:{issue.line}" if issue.line else issue.file
    severity = issue.severity.value
    return (
        f'<article class="explain sev-{severity.lower()}">'
        f'<p class="sev">{escape(severity)}</p>'
        f"<h3>{escape(issue.title)}</h3>"
        f"<p>{escape(issue.explanation or 'This issue has no explanation.')}</p>"
        f"<p><strong>Impact:</strong> {escape(issue.impact or 'n/a')}</p>"
        f"<p><strong>Recommended fix:</strong> {escape(issue.recommendedFix)}</p>"
        f"<p><strong>Where:</strong> <code>{escape(where)}</code></p>"
        f"{_compare(issue, _current_code(root, issue), issue.codeExample)}"
        "</article>"
    )


def collect_explanations(report: FindingReport, *, root: Path | None = None) -> str:
    """One explanation per issue, from the report and the current file. No model."""
    if not report.issues:
        body = "<p>No issues to explain.</p>"
    else:
        body = "".join(_local_explanation(issue, root=root) for issue in report.issues)
    return (
        '<section id="explanations">'
        "<h2>Explanations</h2>"
        "<p>Each issue shows the current code beside the recommended change. "
        "No model call.</p>"
        f"{body}</section>"
    )


def _card_issues(report: FindingReport) -> list[Issue]:
    bands = ("P1", "P2", "P3")
    ordered = [issue for band in bands for issue in report.issues if issue.priority == band]
    return ordered + [issue for issue in report.issues if issue.priority not in bands]


def _splice_diagrams(body: str, report: FindingReport) -> str:
    issues = _card_issues(report)
    root = None
    prov = report.provenance
    if prov is not None and prov.reviewedPath:
        root = Path(prov.reviewedPath)
    pieces = body.split('<article class="finding')
    if len(pieces) != len(issues) + 1:
        return body
    rebuilt = [pieces[0]]
    for issue, piece in zip(issues, pieces[1:], strict=True):
        shown = _compare(issue, _current_code(root, issue), issue.codeExample)
        head, marker, tail = piece.partition("</h3>")
        if marker:
            body, close, rest = tail.partition("</article>")
            piece = (
                head
                + marker
                + shown
                + "<details><summary>Fields</summary>"
                + body
                + "</details>"
                + close
                + rest
            )
        rebuilt.append('<article class="finding' + piece)
    return "".join(rebuilt)


def _fold_developer_detail(body: str) -> str:
    marker = '<h2 id="review-notes">'
    if marker not in body:
        marker = '<h2 id="automated-scanners">'
    if marker not in body or "</main>" not in body:
        return body
    before, rest = body.split(marker, 1)
    detail, after = rest.split("</main>", 1)
    folded = (
        '<details class="more"><summary>Detail for developers</summary>'
        f"{marker}{detail}</details>"
    )
    return f"{before}{folded}</main>{after}"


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
article.finding pre, article.explain pre { margin: 0.9rem 0 0.4rem; }
main p { margin: 0.75rem 0; }
table { border-collapse: collapse; width: 100%; margin: 1.1rem 0; }
th, td { border-bottom: 1px solid #ccc; text-align: left; vertical-align: top;
         padding: 0.45rem 0.6rem; }
blockquote { border-left: 3px solid #888; margin: 1rem 0; padding-left: 1rem; }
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
article.explain { border: 1px solid #ccc; border-radius: 8px; padding: 0.4rem 1.1rem 1.1rem;
                  margin: 1.6rem 0; }
details.more, article.finding details { margin: 1rem 0; }
details summary { font-weight: 700; cursor: pointer; }
figure.flow { margin: 1rem 0 1.25rem; }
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


def render_full_report_html(
    report: FindingReport,
    *,
    markdown: str | None = None,
    explanations: str | None = None,
) -> str:
    """One HTML document for the full gate report. The style is embedded."""
    source = _source_markdown(report, markdown)
    body = _markdown_to_html(source)
    if "<main>" in body:
        body = body.replace("<main>", f"<main>{_TAG_SECTION}", 1)
        body = body.replace(
            "<ol>",
            '<ol><li><a href="#tags">Tags</a></li>',
            1,
        )
    else:
        body = f"{_TAG_SECTION}{body}"
    body = _fold_developer_detail(_splice_diagrams(body, report))
    explanations = _ensure_explanations(report, explanations)
    if explanations:
        item = '<li><a href="#explanations">Explanations</a></li>'
        if "</ol></nav>" in body:
            body = body.replace("</ol></nav>", f"{item}</ol></nav>", 1)
        body = body.replace("</main>", f"{explanations}</main>", 1)
    return _PAGE.replace("__BODY__", body)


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
