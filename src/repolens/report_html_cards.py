"""Issue cards for the HTML gate report: flowchart, compare panes, explanations."""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

from repolens.schema import FindingReport, Issue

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


def _recommended_body(issue: Issue, code: str) -> str:
    parts: list[str] = []
    fix = issue.recommendedFix.strip()
    if fix:
        parts.append(f"<p>{escape(fix)}</p>")
    if code.strip():
        parts.append(
            "<p>One illustration. The project can choose another shape.</p>"
            f"<pre>{escape(code)}</pre>"
        )
    if parts:
        return "".join(parts)
    return "<p>This issue has no recommended change.</p>"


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
        ("One option", change, "#1f6b45"),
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
        "<p>Code under review. This is not a proposed change.</p>"
        if current
        else "<p>The current file was not in the reviewed tree.</p>"
    )
    recommended_body = _recommended_body(issue, recommended)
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


_H2 = re.compile(r'<h2 id="([^"]*)">')
# Empty on purpose. Lifting a heading would put HTML in a different order from Markdown.
_OPEN_SECTIONS: tuple[str, ...] = ()


def _h2_parts(html: str) -> list[tuple[str | None, str]]:
    matches = list(_H2.finditer(html))
    if not matches:
        return [(None, html)]
    parts: list[tuple[str | None, str]] = []
    if matches[0].start():
        parts.append((None, html[: matches[0].start()]))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(html)
        parts.append((match.group(1), html[match.start() : end]))
    return parts


def _lift_sections(html: str, ids: tuple[str, ...]) -> tuple[str, str]:
    wanted = set(ids)
    order = {slug: index for index, slug in enumerate(ids)}
    lifted: list[tuple[int, str]] = []
    rest: list[str] = []
    for slug, chunk in _h2_parts(html):
        if slug in wanted:
            lifted.append((order[slug], chunk))
            continue
        rest.append(chunk)
    lifted.sort(key=lambda item: item[0])
    return "".join(chunk for _index, chunk in lifted), "".join(rest)


def _fold_developer_detail(body: str) -> str:
    marker = '<h2 id="review-notes">'
    if marker not in body:
        marker = '<h2 id="automated-scanners">'
    if marker not in body or "</main>" not in body:
        return body
    before, rest = body.split(marker, 1)
    detail, after = rest.split("</main>", 1)
    lifted, remaining = _lift_sections(marker + detail, _OPEN_SECTIONS)
    folded = (
        '<details class="more"><summary>Detail for developers</summary>'
        f"{remaining}</details>"
    )
    return f"{before}{lifted}{folded}</main>{after}"

