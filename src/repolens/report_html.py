"""Self-contained HTML for the full gate report. No pandoc. No network."""

from __future__ import annotations

from pathlib import Path

from repolens.graph.change_svg import change_figures, cycle_figure
from repolens.report import render_markdown
from repolens.report_charts import complexity_figure, coverage_figure
from repolens.report_html_cards import (
    _splice_diagrams,
    collect_explanations,
    flow_bar,
    fold_reference_lists,
    fold_review_notes,
)
from repolens.report_html_markdown import _H2_IDS, _markdown_to_html
from repolens.report_html_sections import fold_sections
from repolens.schema import FindingReport

__all__ = [
    "collect_explanations",
    "render_full_report_html",
    "write_full_report_html",
    "_H2_IDS",
    "_markdown_to_html",
]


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
