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
    assert "| File | Function | Line | Cyclomatic | Cognitive | Band |" in md
    assert "| `a.py` | `big` | 10 | 40 | 30 | High |" in md
    assert "| `b.py` | `mid` | 3 | 12 | 16 | Medium |" in md
    assert "imported by" not in md
    assert "| P95 cyclomatic / cognitive | 18 / 20 | Informational |" in md
    assert "| P95 cyclomatic |" not in md
    assert "not a sonar server" in md.lower()


def test_complexity_table_states_the_rule_beside_each_number() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        complexity=ComplexityBlock(
            functionsAnalysed=3867,
            issueCount=230,
            mediumCount=230,
            highCount=0,
            maxCyclomatic=20,
            maxCognitive=24,
            p95Cyclomatic=11,
            p95Cognitive=10,
            hotspots=[
                ComplexityHotspot(
                    file="src/repolens/report_sections.py",
                    function="_append_source_files",
                    line=12,
                    cyclomatic=14,
                    cognitive=24,
                ),
                ComplexityHotspot(
                    file="src/edge.py",
                    function="on_medium_line",
                    line=2,
                    cyclomatic=20,
                    cognitive=15,
                ),
                ComplexityHotspot(
                    file="src/edge.py",
                    function="just_over",
                    line=3,
                    cyclomatic=21,
                    cognitive=10,
                ),
                ComplexityHotspot(
                    file="src/edge.py",
                    function="plain",
                    line=4,
                    cyclomatic=1,
                    cognitive=1,
                ),
            ],
        ),
    )
    md = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert report.schemaVersion == "1.0"
    assert "| Metric | Value | Rule / Status |" in md
    assert "| Functions analysed | 3867 | complexity.enabled = true |" in md
    assert "| Hotspot limit | 10 | complexity.hotspot_limit |" in md
    assert "| Sent to the model | 5 | complexity.top_n_ai_explanations |" in md
    assert "| Cyclomatic High cutoff | 20 | complexity.cyclomatic_high |" in md
    assert "| Cognitive High cutoff | 25 | complexity.cognitive_high |" in md
    assert "### Highest cognitive scores" in md
    assert "Top complexity hotspots" not in md
    assert (
        "| Medium (cyclo 11–20 or cog 16–25) | 230 | "
        "Informational — does not enter Plan to fix or fail gate |"
    ) in md
    assert (
        "| Above High (cyclo > 20 or cog > 25) | 0 | "
        "Pass — rows above this enter Plan to fix |"
    ) in md
    assert "| Max cyclomatic | 20 | High cutoff > 20 (Pass) |" in md
    assert "| Max cognitive | 24 | High cutoff > 25 (Pass) |" in md
    assert "| P95 cyclomatic / cognitive | 11 / 10 | Informational |" in md
    assert "Issues (above threshold)" not in md
    assert (
        "| `src/repolens/report_sections.py` | `_append_source_files` | 12 | 14 | 24 | Medium |"
    ) in md
    assert "| `src/edge.py` | `on_medium_line` | 2 | 20 | 15 | Medium |" in md
    assert "| `src/edge.py` | `just_over` | 3 | 21 | 10 | High |" in md
    assert "| `src/edge.py` | `plain` | 4 | 1 | 1 | Clean |" in md


def test_high_count_and_a_max_past_the_cutoff_are_not_a_pass() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        complexity=ComplexityBlock(
            functionsAnalysed=10,
            issueCount=2,
            mediumCount=1,
            highCount=1,
            maxCyclomatic=40,
            maxCognitive=30,
            p95Cyclomatic=18,
            p95Cognitive=20,
        ),
    )
    md = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert (
        "| Above High (cyclo > 20 or cog > 25) | 1 | "
        "Above — rows above this enter Plan to fix |"
    ) in md
    assert "| Max cyclomatic | 40 | High cutoff > 20 (Above) |" in md
    assert "| Max cognitive | 30 | High cutoff > 25 (Above) |" in md
    assert "| Medium (cyclo 11–20 or cog 16–25) | 1 |" in md


def test_older_block_without_a_split_uses_the_max() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        complexity=ComplexityBlock(
            functionsAnalysed=412,
            issueCount=9,
            maxCyclomatic=18,
            maxCognitive=24,
        ),
    )
    md = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert "| Medium (cyclo 11–20 or cog 16–25) | 9 |" in md
    assert "| Above High (cyclo > 20 or cog > 25) | 0 |" in md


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
    assert "### Highest cognitive scores" in md
    assert "| `src/a.py` (imported by 4) | `big` | 10 | 12 | 16 | Medium |" in md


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


def test_complexity_summary_prints_a_custom_limit() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        complexity=ComplexityBlock(
            functionsAnalysed=12,
            hotspotLimit=4,
            topNAiExplanations=2,
        ),
    )
    md = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert "| Hotspot limit | 4 | complexity.hotspot_limit |" in md
    assert "| Sent to the model | 2 | complexity.top_n_ai_explanations |" in md


def test_attach_records_the_config_limits() -> None:
    from repolens.complexity.runner import ComplexityResult
    from repolens.config import RepoLensConfig
    from repolens.pipeline.run_support import _attach_complexity

    cfg = RepoLensConfig()
    cfg.complexity.hotspot_limit = 4
    cfg.complexity.top_n_ai_explanations = 2
    report = FindingReport(confidence=80, summary=Summary())
    _attach_complexity(report, ComplexityResult(block=ComplexityBlock()), cfg)
    assert report.complexity is not None
    assert report.complexity.hotspotLimit == 4
    assert report.complexity.topNAiExplanations == 2
    assert report.complexity.cyclomaticHigh == 20
    assert report.complexity.cognitiveHigh == 25
