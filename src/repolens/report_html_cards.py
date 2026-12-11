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
    """Same order as the Markdown bands: confirmed, then review notes."""
    bands = ("P1", "P2", "P3")
    ordered: list[Issue] = []
    for band in bands:
        band_issues = [issue for issue in report.issues if issue.priority == band]
        ordered.extend(issue for issue in band_issues if issue.source != "llm")
        ordered.extend(issue for issue in band_issues if issue.source == "llm")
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
        if issue.source == "llm":
            rebuilt.append('<article class="finding' + piece)
            continue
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


_NEXT_HEAD = re.compile(r"<h[23] ")
_WHAT_BREAKS_LABELS = {
    "callers": "Callers",
    "missing-companions": "Missing companions",
    "tests": "Tests",
}
_SCOPE_LABELS = {
    "out-of-scope": "Out of scope",
    "model-said-these-do-not-apply": "Model said these do not apply",
}


def _details(summary: str, inner: str) -> str:
    return f"<details><summary>{summary}</summary>{inner}</details>"


def _peel_omitted(block: str) -> tuple[str, str]:
    """Keep test rows in the block. Leave `Omitted …` list items after it."""
    marker = block.find("Omitted ")
    if marker < 0:
        return block, ""
    li = block.rfind("<li>", 0, marker)
    if li < 0:
        return block, ""
    ul = block.rfind("<ul>", 0, li)
    if ul >= 0 and block[ul + len("<ul>") : li].strip() == "":
        return block[:ul], block[ul:]
    if ul >= 0:
        return block[:li] + "</ul>", "<ul>" + block[li:]
    return block[:li], block[li:]


def _h3_span(html: str, slug: str) -> tuple[int, int] | None:
    open_tag = f'<h3 id="{slug}">'
    start = html.find(open_tag)
    if start < 0:
        return None
    rest = html[start + len(open_tag) :]
    nxt = _NEXT_HEAD.search(rest)
    end = start + len(open_tag) + (nxt.start() if nxt else len(rest))
    return start, end


def _peel_model_slice(block: str) -> tuple[str, str]:
    marker = "<p>Model: rows reflect "
    at = block.find(marker)
    stop = block.find("</p>", at) if at >= 0 else -1
    if stop < 0:
        return "", block
    stop += len("</p>")
    return block[at:stop], block[:at] + block[stop:]


def _wrap_h3(html: str, slug: str, summary: str) -> str:
    span = _h3_span(html, slug)
    if span is None:
        return html
    start, end = span
    note, block = _peel_model_slice(html[start:end])
    return html[:start] + note + _details(summary, block) + html[end:]


def _wrap_tests(html: str) -> str:
    span = _h3_span(html, "tests")
    if span is None:
        return html
    start, end = span
    block, tail = _peel_omitted(html[start:end])
    return html[:start] + _details("Tests", block) + tail + html[end:]


def _wrap_paths(html: str) -> str:
    label = "<p>Paths (capped list):</p>"
    start = html.find(label)
    if start < 0:
        return html
    ul = html.find("<ul>", start)
    if ul < 0:
        return html
    close = html.find("</ul>", ul)
    if close < 0:
        return html
    end = close + len("</ul>")
    return html[:start] + _details("Paths", html[start:end]) + html[end:]


_ACT3 = (
    "automated-scanners", "supply-chain", "module-dependencies",
    "complexity-fast-brain", "quality-scorecard-fast-brain",
    "testing-inventory-fast-brain", "architecture-scores",
)
_ACT4 = (
    "review-questions", "metrics", "change-set-scope", "durability-gaps",
    "provenance", "verification", "suppressed", "finding-fields",
    "about", "disclaimer",
)


def _first_id(body: str, slugs: tuple[str, ...]) -> str | None:
    for slug in slugs:
        if f'id="{slug}"' in body:
            return slug
    return None


def flow_bar(body: str) -> str:
    """Four stage links. A stage with no target id is left out."""
    links: list[str] = []
    if 'id="gate-verdict"' in body:
        links.append('<a href="#gate-verdict">1. Verdict &amp; Plan</a>')
    change = _first_id(body, ("what-breaks", "p1-security"))
    if change is not None:
        links.append(f'<a href="#{change}">2. Change &amp; Findings</a>')
    health = _first_id(body, _ACT3)
    if health is not None:
        links.append(f'<a href="#{health}">3. Health &amp; Scanners</a>')
    trail = _first_id(body, _ACT4)
    if trail is not None:
        links.append(f'<a href="#{trail}">4. Review questions &amp; Audit trail</a>')
    if not links:
        return ""
    return '<nav id="flow" class="acts">' + "".join(links) + "</nav>"


_NOTE_GROUP = re.compile(
    r"<p><strong>Review notes</strong></p>"
    r'((?:<article class="finding [^"]* kind-note".*?</article>)+)',
    re.DOTALL,
)
_NOTE_BANDS = (
    ("p1-security", "P1"),
    ("p2-bugs-reliability-performance", "P2"),
    ("p3-architecture-quality", "P3"),
)


def _band_counts(report: FindingReport, priority: str) -> tuple[int, int]:
    issues = [issue for issue in report.issues if issue.priority == priority]
    notes = sum(issue.source == "llm" for issue in issues)
    return notes, len(issues) - notes


def _fold_one_band(body: str, slug: str, notes: int) -> str:
    marker = f'<h2 id="{slug}">'
    start = body.find(marker)
    if start < 0:
        return body
    nxt = body.find("<h2 ", start + len(marker))
    end = nxt if nxt >= 0 else len(body)
    chunk = body[start:end]
    match = _NOTE_GROUP.search(chunk)
    if match is None:
        return body
    noun = "note" if notes == 1 else "notes"
    summary = f"Review notes ({notes} AI {noun} — do not hold the release)."
    folded = f"<details><summary>{summary}</summary>{match.group(1)}</details>"
    chunk = chunk[: match.start()] + folded + chunk[match.end() :]
    return body[:start] + chunk + body[end:]


def fold_review_notes(body: str, report: FindingReport) -> str:
    """Hide a long note group. Confirmed cards and the Markdown stay open."""
    for slug, priority in _NOTE_BANDS:
        notes, confirmed = _band_counts(report, priority)
        if notes == 0 or not (notes > 3 or confirmed == 0):
            continue
        body = _fold_one_band(body, slug, notes)
    return body


_UNREFERENCED = re.compile(
    r"<p><strong>Unreferenced modules \((\d+)\)</strong></p>"
    r"(?P<note><p>.*?</p>)?"
    r"(?P<list><ul>.*?</ul>)",
    re.DOTALL,
)


def _fold_unreferenced(body: str) -> str:
    match = _UNREFERENCED.search(body)
    if match is None:
        return body
    count = match.group(1)
    note = match.group("note") or ""
    listed = match.group("list")
    summary = f"Unreferenced modules ({count})"
    folded = f"{note}<details><summary>{summary}</summary>{listed}</details>"
    return body[: match.start()] + folded + body[match.end() :]


def _fold_flat_list_under(html: str, slug: str, summary: str) -> str:
    """Fold a bullet list under a heading. A tree in that heading stays open."""
    span = _h3_span(html, slug)
    if span is None:
        return html
    start, end = span
    chunk = html[start:end]
    ul = chunk.find("<ul>")
    if ul < 0:
        return html
    close = chunk.find("</ul>", ul)
    if close < 0:
        return html
    close += len("</ul>")
    folded = _details(summary, chunk[ul:close])
    return html[: start + ul] + folded + html[start + close :]


def fold_reference_lists(body: str) -> str:
    for slug in ("callers", "missing-companions"):
        body = _wrap_h3(body, slug, _WHAT_BREAKS_LABELS[slug])
    body = _wrap_tests(body)
    for slug, label in _SCOPE_LABELS.items():
        body = _wrap_h3(body, slug, label)
    body = _fold_flat_list_under(
        body,
        "changed-with-callers-no-importing-tests",
        "Changed with callers, no importing tests",
    )
    return _fold_unreferenced(_wrap_paths(body))

