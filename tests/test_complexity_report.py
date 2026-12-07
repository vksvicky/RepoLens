# tests/test_complexity_report.py
"""B6 — Markdown Top-10 complexity hotspots table."""

from __future__ import annotations

from pathlib import Path

from repolens.report import render_markdown
from repolens.schema import (
    ComplexityBlock,
    ComplexityHotspot,
    FindingReport,
    Summary,
)


def test_render_markdown_includes_top10_complexity_table() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        complexity=ComplexityBlock(
            functionsAnalysed=50,
            issueCount=2,
            maxCyclomatic=40,
            maxCognitive=30,
            p95Cyclomatic=18,
            p95Cognitive=20,
            hotspots=[
                ComplexityHotspot(
                    file="a.py",
                    function="big",
                    line=10,
                    cyclomatic=40,
                    cognitive=30,
                ),
                ComplexityHotspot(
                    file="b.py",
                    function="mid",
                    line=3,
                    cyclomatic=12,
                    cognitive=16,
                ),
            ],
        ),
    )
    md = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert "## Complexity (Fast Brain)" in md
    assert "| File | Function | Line | Cyclomatic | Cognitive |" in md
    assert "| `a.py` | `big` | 10 | 40 | 30 |" in md
    assert "imported by" not in md
    assert "p95 cyclomatic" in md.lower() or "| P95 cyclomatic |" in md
    assert "not a sonar server" in md.lower()


def test_hotspot_row_names_how_many_modules_import_the_file() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        complexity=ComplexityBlock(
            hotspots=[
                ComplexityHotspot(
                    file="src/a.py",
                    function="big",
                    line=10,
                    cyclomatic=12,
                    cognitive=16,
                    importerCount=4,
                )
            ]
        ),
    )
    md = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert "### Top complexity hotspots" in md
    assert "| `src/a.py` (imported by 4) | `big` | 10 | 12 | 16 |" in md


def test_stamp_counts_other_modules_that_import_the_file(tmp_path: Path) -> None:
    from repolens.graph.types import EdgeKind, GraphResult, GraphStatus, ImportEdge, ImportScope
    from repolens.pipeline.run_support import stamp_hotspot_importers

    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text("x = 1\n", encoding="utf-8")
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        complexity=ComplexityBlock(
            hotspots=[
                ComplexityHotspot(
                    file="src/a.py",
                    function="big",
                    line=10,
                    cyclomatic=12,
                    cognitive=16,
                ),
                ComplexityHotspot(
                    file="notes.md",
                    function="prose",
                    line=1,
                    cyclomatic=1,
                    cognitive=1,
                ),
            ]
        ),
    )
    graph = GraphResult(
        status=GraphStatus.OK,
        gated_edges=[
            ImportEdge(
                importer="pkg.b",
                imported="a",
                kind=EdgeKind.RUNTIME,
                scope=ImportScope.MODULE,
            ),
            ImportEdge(
                importer="pkg.c",
                imported="a",
                kind=EdgeKind.RUNTIME,
                scope=ImportScope.MODULE,
            ),
            ImportEdge(
                importer="a",
                imported="a",
                kind=EdgeKind.RUNTIME,
                scope=ImportScope.MODULE,
            ),
        ],
    )
    stamp_hotspot_importers(report, graph, tmp_path)
    assert report.complexity is not None
    assert report.complexity.hotspots[0].importerCount == 2
    assert report.complexity.hotspots[1].importerCount is None

    skipped = GraphResult(status=GraphStatus.SKIPPED, gated_edges=list(graph.gated_edges))
    fresh = report.model_copy(deep=True)
    fresh.complexity.hotspots[0] = fresh.complexity.hotspots[0].model_copy(
        update={"importerCount": None}
    )
    stamp_hotspot_importers(fresh, skipped, tmp_path)
    assert fresh.complexity.hotspots[0].importerCount is None
