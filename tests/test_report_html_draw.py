"""HTML drawing for charts, cycles, change strips, and butterflies."""

from __future__ import annotations

from repolens.schema import (
    ButterflyBlock,
    ButterflyCall,
    ComplexityBlock,
    ComplexityHotspot,
    CoverageBlock,
    FindingReport,
    GraphBlock,
    Issue,
    Severity,
    Summary,
)


def _issue() -> Issue:
    return Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="demo",
        file="src/app.py",
        line=4,
        title="Secret in a log line",
        explanation="Secret in a log line needs a change",
        impact="Secret in a log line can fail the gate",
        recommendedFix="Change the code",
        codeExample="print(1)\n",
        source="scanner",
    )


def test_markdown_blocks_quotes_paths_and_open_fences_become_html() -> None:
    from repolens.report_html import _markdown_to_html

    html = _markdown_to_html(
        "\n".join(
            [
                "### Notes",
                "> quoted line",
                "> [!NOTE]",
                "",
                "- **Path:**",
                "1. src/app.py:4",
                "2. 1 step omitted",
                "",
                "| --- | --- |",
                "",
                "```",
                "unclosed fence",
            ]
        )
    )
    assert "<h3" in html
    assert "<blockquote>" in html
    assert "quoted line" in html
    assert "[!NOTE]" not in html
    assert '<ol class="trace">' in html
    assert 'class="omit"' in html
    assert "<table>" not in html
    assert "unclosed fence" in html


def test_html_draws_cycle_change_butterfly_and_explanations() -> None:
    from repolens.report_html import render_full_report_html

    issue = _issue()
    issue.butterfly = ButterflyBlock(
        function="emit",
        callers=[ButterflyCall(name="main", file="src/cli.py", line=3, depth=1)],
        callees=[ButterflyCall(name="log", file="src/log.py", line=8, depth=1)],
    )
    report = FindingReport(
        confidence=80,
        summary=Summary(high=1),
        issues=[issue],
        cycleCut={"edges": [{"importer": "a", "imported": "b"}]},
        graph=GraphBlock(status="ok", moduleCount=2, packageCount=1, cycleCount=1),
        coverage=CoverageBlock(covered=["sec.injection"], missed=["arch.dry"]),
        complexity=ComplexityBlock(
            functionsAnalysed=1,
            hotspots=[
                ComplexityHotspot(
                    file="src/app.py",
                    function="emit",
                    line=4,
                    cyclomatic=12,
                    cognitive=16,
                )
            ],
        ),
        whatBreaks={
            "callersWithoutTests": ["src/app.py"],
            "callers": [{"changed": "src/app.py", "path": "src/cli.py"}],
        },
    )
    html = render_full_report_html(
        report,
        explanations='<article class="explain"><h3>Fix</h3></article>',
    )
    assert 'class="cycle-cut"' in html
    assert 'class="change-impact"' in html
    assert 'class="butterfly"' in html
    assert 'class="explain"' in html
    assert "<script" not in html


def test_html_draw_helpers_leave_the_page_when_the_figure_is_missing() -> None:
    from repolens.report_html import (
        _draw_butterflies,
        _draw_change_impact,
        _draw_charts,
        _draw_cycle,
    )

    report = FindingReport(confidence=80, summary=Summary())
    assert _draw_charts("<p>plain</p>", report) == "<p>plain</p>"
    assert _draw_change_impact("<p>plain</p>", report) == "<p>plain</p>"
    report.whatBreaks = {
        "callersWithoutTests": ["src/app.py"],
        "callers": [{"changed": "src/app.py", "path": "src/cli.py"}],
    }
    assert _draw_change_impact("<p>no markers</p>", report) == "<p>no markers</p>"
    report.cycleCut = {"edges": []}
    assert _draw_cycle("<p>plain</p>", report) == "<p>plain</p>"
    report.cycleCut = {"edges": [{"importer": "a", "imported": "b"}]}
    drawn = _draw_cycle('<h2 id="module-dependencies">Module dependencies</h2>', report)
    assert 'class="cycle-cut"' in drawn
    issue = _issue()
    issue.butterfly = ButterflyBlock(function="", callers=[], callees=[])
    report.issues = [issue]
    assert _draw_butterflies("<p>plain</p>", report) == "<p>plain</p>"
    issue.butterfly = ButterflyBlock(
        function="emit",
        callers=[],
        callees=[ButterflyCall(name="log", file="src/log.py", line=8, depth=1)],
    )
    drawn = _draw_butterflies("<p><strong>Callees:</strong> log</p>", report)
    assert 'class="butterfly"' in drawn
    issue.butterfly = ButterflyBlock(
        function="emit",
        callers=[ButterflyCall(name="main", file="src/cli.py", line=3, depth=1)],
        callees=[],
    )
    assert _draw_butterflies("<p>no names</p>", report) == "<p>no names</p>"
