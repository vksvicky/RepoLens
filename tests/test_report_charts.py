"""Static SVG charts in the HTML report. No script, no whole-repo graph."""

from __future__ import annotations

from repolens.complexity.thresholds import COGNITIVE_MEDIUM_MAX
from repolens.report import checklist_completeness, render_markdown
from repolens.report_charts import complexity_figure, coverage_figure
from repolens.report_html import render_full_report_html
from repolens.schema import (
    ComplexityBlock,
    ComplexityHotspot,
    CoverageBlock,
    FindingReport,
    Summary,
)


def _report(**kwargs: object) -> FindingReport:
    return FindingReport(confidence=70, summary=Summary(), **kwargs)  # type: ignore[arg-type]


def _hotspot(name: str, *, cyclo: int, cognitive: int, file: str = "src/a.py") -> ComplexityHotspot:
    return ComplexityHotspot(
        file=file,
        function=name,
        line=10,
        cyclomatic=cyclo,
        cognitive=cognitive,
    )


def test_coverage_bars_match_the_checklist_split() -> None:
    report = _report(
        coverage=CoverageBlock(
            covered=["sec.injection", "sec.auth"],
            na={"rel.edge_cases": "No boundary in this tree."},
            missed=["rel.concurrency", "arch.kiss"],
        )
    )
    figure = coverage_figure(report)
    assert "3/5" in figure
    assert f"{checklist_completeness(report)}%" in figure
    assert 'data-part="answered"' in figure
    assert 'data-part="out-of-scope"' in figure
    assert 'data-part="not-answered"' in figure
    answered = _width(figure, 'data-part="answered"')
    skipped = _width(figure, 'data-part="out-of-scope"')
    missed = _width(figure, 'data-part="not-answered"')
    assert answered == skipped * 2
    assert missed == skipped * 2
    assert _band_label(figure, "security") == "2/2"
    assert _band_label(figure, "reliability") == "1/2"
    assert _band_label(figure, "architecture") == "0/1"
    assert "%" not in _band_slice(figure, "security")
    assert "%" not in _band_slice(figure, "reliability")
    assert "%" not in _band_slice(figure, "architecture")
    assert "safety score" in figure
    assert 'fill="CanvasText"' in figure
    assert "#1f2933" not in figure
    assert "% secure" not in figure
    assert "<script" not in figure
    assert int(_attr(figure, "height")) <= 160


def test_coverage_bars_omit_an_empty_checklist() -> None:
    assert coverage_figure(_report()) == ""
    assert coverage_figure(_report(coverage=CoverageBlock())) == ""


def test_all_answered_draws_one_segment() -> None:
    report = _report(coverage=CoverageBlock(covered=["sec.injection"]))
    figure = coverage_figure(report)
    assert 'data-part="answered"' in figure
    assert 'data-part="not-answered"' not in figure
    assert 'data-band="reliability"' not in figure
    assert 'data-band="architecture"' not in figure


def test_complexity_bars_show_the_top_eight_and_the_diff() -> None:
    hotspots = [
        _hotspot("merge_graph_results", cyclo=30, cognitive=31, file="src/merge.py"),
        *[
            _hotspot(f"fn{index}", cyclo=index, cognitive=index, file=f"src/f{index}.py")
            for index in range(9)
        ],
    ]
    report = _report(
        complexity=ComplexityBlock(hotspots=hotspots),
        whatBreaks={"changeSet": ["src/merge.py"]},
    )
    figure = complexity_figure(report)
    assert figure.count("data-hotspot=") == 8
    assert 'data-hotspot="merge_graph_results"' in figure
    assert 'data-diff="yes"' in figure
    assert "30 / 31" in figure
    assert f'data-threshold="{COGNITIVE_MEDIUM_MAX}"' in figure
    assert "Hotspot limit (complexity.hotspot_limit) = 10." in figure
    assert "Sent to the model (complexity.top_n_ai_explanations) = 5." in figure
    assert "(complexity.cognitive_high) = 25." in figure
    assert "(complexity.cyclomatic_high) = 20." in figure
    assert 'fill="CanvasText"' in figure
    assert "#1f2933" not in figure
    assert "The line is 25." not in figure
    assert 'data-hotspot="fn8"' not in figure
    assert "fn0" in figure
    assert 'data-hotspot="fn0"' in figure
    assert figure.count('data-diff="yes"') == 1
    assert "<script" not in figure
    assert int(_attr(figure, "height")) <= 160


def test_complexity_bars_keep_the_whole_function_name() -> None:
    name = "_render_coverage_section"
    report = _report(
        complexity=ComplexityBlock(hotspots=[_hotspot(name, cyclo=25, cognitive=36)])
    )
    figure = complexity_figure(report)
    assert f">{name}<" in figure
    assert "…" not in figure
    bar_x = int(figure.split("<rect", 1)[1].split('x="', 1)[1].split('"', 1)[0])
    assert bar_x > len(name) * 7
    score_x = int(figure.split(">25 / 36<", 1)[0].rsplit('x="', 1)[1].split('"', 1)[0])
    view_w = int(figure.split('viewBox="0 0 ', 1)[1].split(" ", 1)[0])
    assert score_x + 48 < view_w


def test_complexity_bars_skip_an_empty_list_and_a_neighbour() -> None:
    assert complexity_figure(_report()) == ""
    report = _report(
        complexity=ComplexityBlock(hotspots=[_hotspot("plain", cyclo=4, cognitive=4)]),
        whatBreaks={"changeSet": ["src/other.py"]},
    )
    figure = complexity_figure(report)
    assert 'data-diff="yes"' not in figure
    assert "4 / 4" in figure


def test_html_places_coverage_in_the_open_page_and_complexity_under_its_heading() -> None:
    report = _report(
        coverage=CoverageBlock(
            covered=["sec.injection"],
            missed=["arch.kiss"],
        ),
        complexity=ComplexityBlock(
            hotspots=[_hotspot("merge_graph_results", cyclo=30, cognitive=31)]
        ),
    )
    page = render_full_report_html(report)
    coverage = page.find('class="chart coverage-bars"')
    complexity = page.find('class="chart complexity-bars"')
    folded = page.find("<details")
    assert coverage >= 0
    if folded >= 0:
        assert coverage < folded
    marker = page.find('id="highest-cognitive-scores"')
    assert marker >= 0
    assert complexity > marker
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "<svg" not in markdown


def _band_slice(figure: str, key: str) -> str:
    return figure.split(f'data-band="{key}"', 1)[1].split("</g>", 1)[0]


def _band_label(figure: str, key: str) -> str:
    return _band_slice(figure, key).rsplit('font-size="12">', 1)[1].split("<", 1)[0]


def _width(figure: str, marker: str) -> float:
    piece = figure.split(marker, 1)[1]
    return float(piece.split('width="', 1)[1].split('"', 1)[0])


def _attr(figure: str, name: str) -> str:
    return figure.split(f'{name}="', 1)[1].split('"', 1)[0]
