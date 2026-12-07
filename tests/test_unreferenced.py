"""Modules nothing imports, and modules still imported after a removed import."""

from __future__ import annotations

from repolens.graph.types import EdgeKind, GraphResult, GraphStatus, ImportEdge, ImportScope
from repolens.graph.unreferenced import (
    removed_imports_from_diff,
    still_imported_after_change,
    unreferenced_modules,
)
from repolens.report import render_markdown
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
    assert "Nothing in this tree imports `orphan`." in markdown
    assert "`used` is still imported by `other`." in markdown
    assert "### Unreferenced" not in markdown
