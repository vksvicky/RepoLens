"""Modules nothing imports, and modules still imported after a removed import."""

from __future__ import annotations

from repolens.graph.types import EdgeKind, GraphResult, GraphStatus, ImportEdge, ImportScope
from repolens.graph.unreferenced import (
    removed_imports_from_diff,
    still_imported_after_change,
    unreferenced_modules,
)
from repolens.report import render_markdown
from repolens.report_html import render_full_report_html
from repolens.schema import FindingReport, GraphBlock, StillImported, Summary
from repolens.triage import fail_on_triggered


def _edge(importer: str, imported: str) -> ImportEdge:
    return ImportEdge(
        importer=importer,
        imported=imported,
        kind=EdgeKind.RUNTIME,
        scope=ImportScope.MODULE,
    )


def _graph(*edges: ImportEdge, names: tuple[str, ...]) -> GraphResult:
    return GraphResult(
        status=GraphStatus.OK,
        gated_edges=list(edges),
        module_names=names,
        module_count=len(names),
    )


def test_unreferenced_modules_skip_tests_main_and_entry_points() -> None:
    graph = _graph(
        _edge("app", "used"),
        names=("app", "used", "orphan", "tests.test_app", "pkg.__main__", "repolens.cli"),
    )
    names = unreferenced_modules(graph, entry_points=("repolens.cli",))
    assert names == ["orphan"]


def test_still_imported_names_the_module_and_who_still_imports_it() -> None:
    graph = _graph(_edge("other", "used"), names=("other", "used", "app"))
    kept = still_imported_after_change(graph, [("app.py", "used")])
    assert kept == [("used", ["other"])]


def test_removed_import_pairs_come_from_the_diff() -> None:
    diff = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1,2 +1,1 @@
-import used
 x = 1
"""
    assert removed_imports_from_diff(diff) == [("app.py", "used")]


def _census_report() -> FindingReport:
    many = [f"mod{index:02d}" for index in range(6)]
    return FindingReport(
        confidence=80,
        summary=Summary(),
        graph=GraphBlock(
            status="ok",
            moduleCount=20,
            unreferencedModules=[f"orphan{index:02d}" for index in range(12)],
            stillImported=[
                StillImported(module="repolens.schema", importers=many),
                StillImported(module="repolens.report_html", importers=["repolens.cli.export"]),
                StillImported(module="repolens.graph", importers=["z", "a"]),
            ],
        ),
    )


def test_still_imported_table_sorts_fewest_callers_first_and_caps_names() -> None:
    report = _census_report()
    markdown = render_markdown(report, mode="full", commit_go="go", push_go="go")
    html_order = markdown.index("`repolens.report_html`")
    graph_order = markdown.index("`repolens.graph`")
    schema_order = markdown.index("`repolens.schema`")
    assert html_order < graph_order < schema_order
    assert "`repolens.cli.export` (1)" in markdown
    assert "`a`, `z` (2)" in markdown
    assert "`mod00`, `mod01`, `mod02`, `mod03` (+2 more)" in markdown
    assert "`mod04`" not in markdown
    assert report.graph is not None
    assert report.graph.stillImported[0].importers == [f"mod{index:02d}" for index in range(6)]


def test_long_unreferenced_list_stays_flat_and_folds_in_html() -> None:
    report = _census_report()
    markdown = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert "**Unreferenced modules (12)**" in markdown
    assert "No static in-repo import points at these modules" in markdown
    assert "this is a fact, not a gate failure" in markdown
    assert "- `orphan00`" in markdown
    assert "- `orphan09`" in markdown
    assert "- `orphan10`" not in markdown
    assert "- (+2 more)" in markdown
    assert "<details>" not in markdown
    html = render_full_report_html(report)
    start = html.index("<summary>Unreferenced modules (12)</summary>")
    close = html.index("</details>", start)
    folded = html[start:close]
    assert "orphan00" in folded
    assert "repolens.schema" not in folded
    assert "plugins/packs" not in folded
    assert html.index("plugins/packs") < start
    assert "(+2 more)" in html


def test_unreferenced_list_does_not_change_exit_code() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        graph=GraphBlock(
            status="ok",
            moduleCount=3,
            unreferencedModules=["orphan"],
        ),
    )
    assert fail_on_triggered(report, "HIGH") is False
    assert report.issues == []
    shown = report.model_copy(
        update={
            "graph": GraphBlock(
                status="ok",
                moduleCount=3,
                unreferencedModules=["orphan"],
                stillImported=[StillImported(module="used", importers=["other"])],
            )
        }
    )
    markdown = render_markdown(shown, mode="full", commit_go="go", push_go="go")
    assert "## Module dependencies" in markdown
    assert "**Unreferenced modules (1)**" in markdown
    assert "```text\norphan\n```" in markdown
    assert "`used` | `other` (1)" in markdown
    assert "is still imported by" not in markdown
    assert "### Unreferenced" not in markdown
