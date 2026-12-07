"""The graph map command."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from types import SimpleNamespace

from typer.testing import CliRunner as TyperCliRunner

from repolens.cli import commands_graph
from repolens.cli.app import app
from repolens.graph.map import (
    attach_graph_map,
    build_graph_map,
    graph_map_markdown,
)
from repolens.graph.types import (
    CycleGroup,
    EdgeKind,
    GraphResult,
    GraphStatus,
    ImportEdge,
    ImportScope,
)
from repolens.schema import FindingReport, Summary


def edge(importer: str, imported: str, line: int | None = 1) -> ImportEdge:
    return ImportEdge(importer, imported, EdgeKind.RUNTIME, ImportScope.MODULE, line)


def result(
    edges: list[ImportEdge],
    *,
    module_names: tuple[str, ...] = (),
    workspace: tuple[str, ...] = (),
    cycles: list[CycleGroup] | None = None,
    status: GraphStatus = GraphStatus.OK,
    gaps: list[str] | None = None,
) -> GraphResult:
    return GraphResult(
        status=status,
        gated_edges=edges,
        module_names=module_names,
        workspace_packages=workspace,
        cycles=cycles or [],
        durability_gaps=gaps or [],
    )


def labels_of(mermaid: str) -> set[str]:
    out = set()
    for line in mermaid.splitlines():
        if '["' in line:
            out.add(line.split('["', 1)[1].rsplit('"]', 1)[0])
    return out

# --- CLI -----------------------------------------------------------------


class CliRunner(TyperCliRunner):
    """Click 8.1 took ``mix_stderr``; Typer 0.29 separates stdout and stderr already."""

    def __init__(
        self,
        *args: object,
        mix_stderr: bool = False,
        **kwargs: object,
    ) -> None:
        if mix_stderr:
            raise TypeError("stdout and stderr must stay separate")
        super().__init__(*args, **kwargs)


runner = CliRunner(mix_stderr=False)


def test_map_bad_format_writes_stderr_only(tmp_path: Path) -> None:
    result = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "xml"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "format" in result.stderr.lower()


def test_map_failed_graph_writes_gaps_to_stderr(tmp_path: Path) -> None:
    result = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "json"])
    assert result.exit_code == 3
    assert result.stdout == ""
    assert result.stderr.strip() != ""


def test_map_skipped_mermaid_comment(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    pkg = root / "mypkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "a.py").write_text("x = 1\n", encoding="utf-8")
    (root / ".repolens.toml").write_text("[graph]\nenabled = false\n", encoding="utf-8")
    result = runner.invoke(app, ["graph", "map", "--path", str(root), "--format", "mermaid"])
    assert result.exit_code == 0
    assert result.stdout.startswith("%% graph skipped:")
    assert "\n" not in result.stdout.strip()
    assert result.stderr.strip() != ""
    assert "%%" not in result.stderr


def test_map_command_echoes_errors_without_scanners_or_model() -> None:
    source = inspect.getsource(commands_graph.graph_map)
    assert "typer.echo" in source
    assert "console.print" not in source
    assert "_graph(" not in source
    module_source = inspect.getsource(commands_graph)
    assert "run_scanners" not in module_source
    assert "chat_completion" not in module_source
    assert commands_graph.graph_map.__doc__ == (
        "Dependency outline, package rollup, and communities from the import graph. No LLM."
    )


def _disable_graph(root: Path) -> None:
    pkg = root / "mypkg"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "a.py").write_text("x = 1\n", encoding="utf-8")
    (root / ".repolens.toml").write_text("[graph]\nenabled = false\n", encoding="utf-8")


def test_map_skipped_json_and_text(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    _disable_graph(root)
    as_json = runner.invoke(app, ["graph", "map", "--path", str(root), "--format", "json"])
    assert as_json.exit_code == 0
    assert as_json.stderr.strip() != ""
    assert "%%" not in as_json.stderr
    payload = json.loads(as_json.stdout)
    assert payload["status"] == "skipped"
    assert payload["isolatedModules"] == 0
    assert payload["outline"]["edges"] == []
    assert payload["packages"]["groups"] == []
    assert payload["packages"]["edges"] == []
    assert payload["communities"] == []
    assert payload["notes"]
    text = runner.invoke(app, ["graph", "map", "--path", str(root), "--format", "text"])
    assert text.exit_code == 0
    assert text.stderr.strip() != ""
    assert "%%" not in text.stderr
    notes = [str(note) for note in payload["notes"]]
    assert text.stdout.splitlines() == [" ".join(note.split()) for note in notes]
    assert text.stderr.strip() == " ".join("; ".join(notes).split())


def test_map_skipped_collapses_whitespace(tmp_path: Path, monkeypatch) -> None:
    graph = result([], status=GraphStatus.SKIPPED, gaps=["alpha\nbeta", "gamma  delta"])
    monkeypatch.setattr(commands_graph, "analyse_repo_graph", lambda *_a, **_k: graph)
    note = "alpha beta; gamma delta"
    mermaid = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "mermaid"])
    assert mermaid.exit_code == 0
    assert mermaid.stdout == f"%% graph skipped: {note}\n"
    assert mermaid.stderr == f"{note}\n"
    text = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "text"])
    assert text.exit_code == 0
    assert text.stdout == "alpha beta\ngamma delta\n"
    assert text.stderr == f"{note}\n"
    as_json = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "json"])
    payload = json.loads(as_json.stdout)
    assert payload["status"] == "skipped"
    assert payload["notes"] == ["alpha\nbeta", "gamma  delta"]
    assert payload["isolatedModules"] == 0
    assert payload["outline"]["edges"] == []
    assert payload["packages"]["groups"] == []
    assert payload["packages"]["edges"] == []
    assert payload["communities"] == []
    assert as_json.stderr == f"{note}\n"


def test_map_skipped_empty_gaps_say_graph_skipped(tmp_path: Path, monkeypatch) -> None:
    graph = result([], status=GraphStatus.SKIPPED, gaps=[])
    monkeypatch.setattr(commands_graph, "analyse_repo_graph", lambda *_a, **_k: graph)
    mermaid = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "mermaid"])
    assert mermaid.exit_code == 0
    assert mermaid.stdout == "%% graph skipped: graph skipped\n"
    assert mermaid.stderr == "graph skipped\n"
    text = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "text"])
    assert text.stdout == "graph skipped\n"
    assert text.stderr == "graph skipped\n"
    payload = json.loads(
        runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "json"]).stdout
    )
    assert payload["status"] == "skipped"
    assert payload["notes"] == ["graph skipped"]
    assert payload["isolatedModules"] == 0
    assert payload["communities"] == []


def test_map_ok_formats_match_built_map(tmp_path: Path, monkeypatch) -> None:
    graph = result([edge("pkg.a", "pkg.b")], module_names=("pkg.a", "pkg.b"))
    monkeypatch.setattr(commands_graph, "analyse_repo_graph", lambda *_a, **_k: graph)
    expected = build_graph_map(graph).as_dict()

    as_json = runner.invoke(app, ["graph", "map", "--path", str(tmp_path)])
    assert as_json.exit_code == 0
    assert as_json.stderr == ""
    assert json.loads(as_json.stdout) == expected

    text = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "text"])
    assert text.exit_code == 0
    assert text.stderr == ""
    lines = list(expected["notes"])
    lines += [f"{item['importer']} → {item['imported']}" for item in expected["packages"]["edges"]]
    lines += [
        f"{row['id']} {row['label']} {len(row['members'])} {row['cohesion']}"
        for row in expected["communities"]
    ]
    assert text.stdout == "\n".join(lines) + "\n"

    mermaid = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "mermaid"])
    assert mermaid.exit_code == 0
    assert mermaid.stderr == ""
    assert mermaid.stdout == expected["outline"]["mermaid"] + "\n"
    assert "```" not in mermaid.stdout


def test_map_partial_writes_the_map_and_keeps_stderr_empty(tmp_path: Path, monkeypatch) -> None:
    graph = result(
        [edge("pkg.a", "pkg.b")],
        module_names=("pkg.a", "pkg.b"),
        status=GraphStatus.PARTIAL,
        gaps=["grimp failed"],
    )
    monkeypatch.setattr(commands_graph, "analyse_repo_graph", lambda *_a, **_k: graph)
    as_json = runner.invoke(app, ["graph", "map", "--path", str(tmp_path), "--format", "json"])
    assert as_json.exit_code == 0
    assert as_json.stderr == ""
    payload = json.loads(as_json.stdout)
    assert payload == build_graph_map(graph).as_dict()
    assert payload["status"] == "partial"
    assert payload["notes"][0] == "grimp failed"


def test_markdown_omits_heading_without_map() -> None:
    assert graph_map_markdown(SimpleNamespace(graphMap=None)) == []
    assert graph_map_markdown(SimpleNamespace()) == []


def test_markdown_includes_outline_fence() -> None:
    report = SimpleNamespace(
        graphMap={
            "notes": ["Outline kept 1 of 1 modules and 1 of 1 edges."],
            "outline": {"mermaid": 'flowchart LR\n  n0["a"]\n  n0 --> n0'},
            "packages": {"groups": ["a"], "edges": []},
            "communities": [],
        }
    )
    text = "\n".join(graph_map_markdown(report))
    assert "## Graph map" in text
    assert "```mermaid" in text


def test_markdown_lists_package_edges_communities_and_notes() -> None:
    report = SimpleNamespace(
        graphMap={
            "notes": ["Isolated modules: 2."],
            "outline": {"mermaid": "flowchart LR\n  %% no module edges"},
            "packages": {
                "groups": ["pkg.a", "pkg.b"],
                "edges": [{"importer": "pkg.a", "imported": "pkg.b"}],
            },
            "communities": [{"label": "pkg", "members": ["pkg.a", "pkg.b"], "cohesion": 0.5}],
        }
    )
    text = "\n".join(graph_map_markdown(report))
    assert "- pkg.a -> pkg.b" in text
    assert "pkg" in text and "2 modules" in text
    assert "- Isolated modules: 2." in text


def test_attach_sets_map_only_for_ok_and_partial() -> None:
    report = FindingReport(confidence=80, summary=Summary())
    ok = GraphResult(
        status=GraphStatus.OK,
        gated_edges=[ImportEdge("pkg.a", "pkg.b", EdgeKind.RUNTIME, ImportScope.MODULE, 1)],
        module_names=("pkg.a", "pkg.b"),
        module_count=2,
    )
    attach_graph_map(report, ok)
    assert report.graphMap is not None
    issues_before = list(report.issues)
    attach_graph_map(report, GraphResult(status=GraphStatus.SKIPPED))
    assert report.graphMap is None
    assert report.issues == issues_before


def test_attach_none_result_and_failed_status_leave_null() -> None:
    report = FindingReport(confidence=80, summary=Summary())
    attach_graph_map(report, None)
    assert report.graphMap is None
    attach_graph_map(report, GraphResult(status=GraphStatus.FAILED))
    assert report.graphMap is None


def test_attach_keeps_summary_and_schema_version() -> None:
    report = FindingReport(confidence=80, summary=Summary(high=1))
    ok = GraphResult(
        status=GraphStatus.PARTIAL,
        gated_edges=[edge("pkg.a", "pkg.b")],
        module_names=("pkg.a", "pkg.b"),
        module_count=2,
    )
    attach_graph_map(report, ok)
    assert report.graphMap is not None
    assert report.summary.high == 1
    assert report.schemaVersion == "1.0"
    assert json.loads(report.model_dump_json())["graphMap"]["status"] == "partial"


def test_finished_report_default_has_null_graph_map() -> None:
    report = FindingReport(confidence=80, summary=Summary())
    assert report.graphMap is None
    assert json.loads(report.model_dump_json())["graphMap"] is None


def test_render_markdown_omits_the_repo_map_even_when_the_field_is_set() -> None:
    from repolens.report import render_markdown

    report = FindingReport(confidence=80, summary=Summary())
    attach_graph_map(
        report,
        GraphResult(
            status=GraphStatus.OK,
            gated_edges=[edge("pkg.a", "pkg.b")],
            module_names=("pkg.a", "pkg.b"),
            module_count=2,
        ),
    )
    text = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert report.graphMap is not None
    assert "## Graph map" not in text


def test_stamp_finished_report_stores_a_cycle_cut_instead_of_the_repo_map() -> None:
    from repolens.pipeline import run_finish

    source = inspect.getsource(run_finish._stamp_finished_report)
    assert "attach_graph_map" not in source
    assert "review_cycle_cut" in source
