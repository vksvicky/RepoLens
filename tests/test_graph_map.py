"""Pure graph map: outline, package rollup, communities."""

from __future__ import annotations

import inspect
import json
import random
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from typer.testing import CliRunner as TyperCliRunner

from repolens.cli import commands_graph
from repolens.cli.app import app
from repolens.graph import map as graph_map
from repolens.graph.map import (
    GraphMap,
    attach_graph_map,
    build_graph_map,
    build_outline,
    escape_mermaid_label,
    finish_communities,
    graph_map_markdown,
    propagate_labels,
    unique_pairs,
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


# --- helpers -------------------------------------------------------------


def test_escape_removes_quote_and_closing_bracket() -> None:
    escaped = escape_mermaid_label('@scope/pkg "x"]')
    assert '"' not in escaped
    assert "]" not in escaped
    assert escaped.startswith("@scope/pkg")


def test_escape_flattens_newlines() -> None:
    assert escape_mermaid_label("a\r\nb\nc") == "a  b c"


def test_unique_pairs_drops_self_loops_and_duplicates() -> None:
    pairs = [("a", "b"), ("a", "b"), ("b", "b"), ("b", "a")]
    assert unique_pairs(pairs) == [("a", "b"), ("b", "a")]


def test_propagate_labels_pair_converges_in_place() -> None:
    labels, stopped = propagate_labels(["a", "b"], {"a": ["b"], "b": ["a"]})
    assert labels["a"] == labels["b"]
    assert stopped is False


def test_propagate_labels_reports_unconverged_last_pass() -> None:
    _, stopped = propagate_labels(["a", "b"], {"a": ["b"], "b": ["a"]}, max_passes=1)
    assert stopped is True


def test_propagate_labels_zero_passes_is_unchanged_and_not_stopped() -> None:
    labels, stopped = propagate_labels(["a", "b"], {"a": ["b"], "b": ["a"]}, max_passes=0)
    assert labels == {"a": "a", "b": "b"}
    assert stopped is False


def test_propagate_labels_tie_goes_to_smallest_label() -> None:
    labels, _ = propagate_labels(["a", "b", "c"], {"c": ["a", "b"], "a": [], "b": []})
    assert labels["c"] == "a"


# --- readout split -------------------------------------------------------


def test_workspace_edge_and_module_edge_land_in_different_readouts() -> None:
    gm = build_graph_map(
        result(
            [edge("web", "api", None), edge("pkg.a", "pkg.b")],
            workspace=("web", "api"),
        )
    ).as_dict()
    assert gm["packages"]["edges"] == [{"importer": "web", "imported": "api"}]
    assert gm["outline"]["edges"] == [{"importer": "pkg.a", "imported": "pkg.b"}]
    assert labels_of(gm["outline"]["mermaid"]) == {"pkg.a", "pkg.b"}
    assert gm["packages"]["source"] == "workspace"
    assert gm["packages"]["depth"] is None
    assert gm["packages"]["groups"] == ["api", "web"]


def test_workspace_package_without_edge_is_still_a_group() -> None:
    gm = build_graph_map(result([], workspace=("web", "lonely"))).as_dict()
    assert gm["packages"]["groups"] == ["lonely", "web"]
    assert "Package rollup has no edge between groups." in gm["notes"]


def test_workspace_name_on_module_edge_is_noted() -> None:
    gm = build_graph_map(result([edge("web", "lib.x")], workspace=("web", "api")))
    assert "Workspace package name also appears on a module edge: web." in gm.notes


def test_pair_on_two_lines_counts_once() -> None:
    gm = build_graph_map(result([edge("a.x", "a.y", 1), edge("a.x", "a.y", 2)])).as_dict()
    assert gm["outline"]["edgesTotal"] == 1
    assert gm["outline"]["edgesKept"] == 1
    assert gm["communities"][0]["cohesion"] == 0.5


# --- package rollup ------------------------------------------------------


def test_rollup_depth_two_when_one_first_segment() -> None:
    gm = build_graph_map(result([edge("repolens.graph.build", "repolens.cli.app")])).as_dict()
    assert gm["packages"]["source"] == "modules"
    assert gm["packages"]["depth"] == 2
    assert gm["packages"]["groups"] == ["repolens.cli", "repolens.graph"]
    assert gm["packages"]["edges"] == [{"importer": "repolens.graph", "imported": "repolens.cli"}]


def test_rollup_depth_one_when_first_segments_differ() -> None:
    gm = build_graph_map(result([edge("alpha.x.y", "beta.z")])).as_dict()
    assert gm["packages"]["depth"] == 1
    assert gm["packages"]["groups"] == ["alpha", "beta"]
    assert gm["packages"]["edges"] == [{"importer": "alpha", "imported": "beta"}]


def test_rollup_short_name_stays_whole() -> None:
    gm = build_graph_map(result([edge("repolens", "repolens.cli.app")])).as_dict()
    assert gm["packages"]["depth"] == 2
    assert gm["packages"]["groups"] == ["repolens", "repolens.cli"]


def test_rollup_same_group_has_note_and_no_self_loop() -> None:
    gm = build_graph_map(
        result(
            [
                edge("repolens.graph.build", "repolens.graph.types"),
                edge("repolens.graph.types", "repolens.graph.merge"),
            ]
        )
    ).as_dict()
    assert gm["packages"]["groups"] == ["repolens.graph"]
    assert gm["packages"]["edges"] == []
    assert "Package rollup has no edge between groups." in gm["notes"]
    for line in gm["outline"]["mermaid"].splitlines():
        if "-->" in line:
            left, right = (s.strip() for s in line.split("-->"))
            assert left != right


def test_rollup_forty_one_workspace_groups_drops_one_and_its_edges() -> None:
    names = tuple(f"p{i:02d}" for i in range(41))
    gm = build_graph_map(
        result([edge("p40", "p00", None), edge("p00", "p01", None)], workspace=names)
    ).as_dict()
    assert len(gm["packages"]["groups"]) == 40
    assert "p40" not in gm["packages"]["groups"]
    for e in gm["packages"]["edges"]:
        assert "p40" not in (e["importer"], e["imported"])
    assert gm["packages"]["edges"] == [{"importer": "p00", "imported": "p01"}]
    assert "Package rollup kept 40 of 41 groups." in gm["notes"]


def test_rollup_forty_groups_has_no_cap_note() -> None:
    names = tuple(f"p{i:02d}" for i in range(40))
    gm = build_graph_map(result([], workspace=names))
    assert not any(n.startswith("Package rollup kept") for n in gm.notes)


# --- outline -------------------------------------------------------------


def test_outline_caps_nodes_and_keeps_low_degree_cycle() -> None:
    edges = [
        edge(f"aaa.n{i:02d}", f"aaa.n{(i + j) % 50:02d}") for i in range(50) for j in (1, 2, 3)
    ]
    edges += [edge("zzz.a", "zzz.b"), edge("zzz.b", "zzz.c"), edge("zzz.c", "zzz.a")]
    cycle = CycleGroup(modules=("zzz.a", "zzz.b", "zzz.c"))
    gm = build_graph_map(result(edges, cycles=[cycle])).as_dict()
    assert gm["outline"]["nodesKept"] == 40
    assert gm["outline"]["nodesTotal"] == 53
    assert {"zzz.a", "zzz.b", "zzz.c"} <= labels_of(gm["outline"]["mermaid"])
    assert gm["outline"]["edgesKept"] <= 80
    assert len(gm["outline"]["edges"]) == gm["outline"]["edgesKept"]


def test_outline_ring_of_45_keeps_first_40_by_name() -> None:
    names = [f"r{i:02d}" for i in range(45)]
    edges = [edge(names[i], names[(i + 1) % 45]) for i in range(45)]
    gm = build_graph_map(
        result(edges, cycles=[CycleGroup(modules=tuple(sorted(names)))])
    ).as_dict()
    assert gm["outline"]["nodesKept"] == 40
    assert labels_of(gm["outline"]["mermaid"]) == set(names[:40])
    assert not labels_of(gm["outline"]["mermaid"]) & set(names[40:])


def test_outline_edges_have_both_ends_kept_and_cycle_edges_first() -> None:
    names = [f"r{i:02d}" for i in range(3)]
    edges = [edge("x", "y"), edge("r00", "r01"), edge("r01", "r02"), edge("r02", "r00")]
    out = build_outline(
        [(e.importer, e.imported) for e in edges],
        [CycleGroup(modules=tuple(names))],
    )
    assert out.edges[:3] == [("r00", "r01"), ("r02", "r00"), ("r01", "r02")]
    assert out.edges[3] == ("x", "y")


def test_outline_edges_capped_at_80() -> None:
    edges = [("hub", f"s{i:03d}") for i in range(39)] + [
        (f"s{i:03d}", f"s{j:03d}") for i in range(39) for j in range(i + 1, 39)
    ]
    out = build_outline(edges, [])
    assert out.nodes_kept == 40
    assert out.edges_kept == 80
    assert out.edges_total == len(set(edges))


def test_outline_isolated_count_and_package_not_a_node() -> None:
    gm = build_graph_map(
        result(
            [edge("m.a", "m.b")],
            module_names=("m.a", "m.b", "m.c", "m.d", "m.e"),
            workspace=("pkg",),
        )
    ).as_dict()
    assert gm["isolatedModules"] == 3
    assert "Isolated modules: 3." in gm["notes"]
    assert "pkg" not in labels_of(gm["outline"]["mermaid"])


def test_isolated_never_negative_and_no_note_at_zero() -> None:
    gm = build_graph_map(result([edge("a.x", "b.y")], module_names=("a.x",))).as_dict()
    assert gm["isolatedModules"] == 0
    assert not any(n.startswith("Isolated modules") for n in gm["notes"])


def test_isolated_ignores_self_loops() -> None:
    gm = build_graph_map(
        result([edge("m.a", "m.a"), edge("m.b", "m.c")], module_names=("m.a", "m.b", "m.c"))
    ).as_dict()
    assert gm["isolatedModules"] == 1


def test_outline_uses_quoted_label_and_dotless_arrow_lines() -> None:
    gm = build_graph_map(result([edge("app/foo-bar.ts", "app/other.ts")])).as_dict()
    mermaid = gm["outline"]["mermaid"]
    assert mermaid.startswith("flowchart LR")
    assert 'n0["app/foo-bar.ts"]' in mermaid
    arrow_lines = [ln for ln in mermaid.splitlines() if "-->" in ln]
    assert arrow_lines == ["  n0 --> n1"]
    assert all("." not in ln for ln in arrow_lines)


def test_outline_no_edges_body() -> None:
    gm = build_graph_map(result([])).as_dict()
    assert gm["outline"]["mermaid"] == "flowchart LR\n  %% no module edges"
    assert gm["outline"]["edges"] == []
    assert "Outline kept 0 of 0 modules and 0 of 0 edges." in gm["notes"]


def test_outline_note_reports_counts() -> None:
    gm = build_graph_map(result([edge("a.x", "a.y")]))
    assert "Outline kept 2 of 2 modules and 1 of 1 edges." in gm.notes


def test_outline_shortened_to_ceiling_adds_fixed_note() -> None:
    long_name = "pkg." + "x" * 60
    out = build_outline([(long_name, "pkg.b")], [], max_chars=40)
    assert "Outline shortened to the 8000 character Mermaid ceiling." in out.notes
    assert len(out.mermaid) <= 40
    assert graph_map.OUTLINE_MAX_CHARS == 8000


def test_outline_within_ceiling_has_no_shortened_note() -> None:
    out = build_outline([("a", "b")], [], max_chars=8000)
    assert not any("shortened" in n for n in out.notes)


def test_outline_shortening_drops_edges_before_nodes() -> None:
    pairs = [("aa", "bb"), ("bb", "cc")]
    full = build_outline(pairs, [], max_chars=8000)
    limit = len(full.mermaid) - 1
    out = build_outline(pairs, [], max_chars=limit)
    assert out.nodes_kept == 3
    assert out.edges_kept == 1
    assert out.edges == full.edges[:1]
    assert len(out.mermaid) <= limit


# --- determinism ---------------------------------------------------------


def _sample_edges() -> list[ImportEdge]:
    names = [f"pkg.m{i}" for i in range(12)]
    return [edge(names[i], names[(i * 5 + 3) % 12], i + 1) for i in range(12)] + [
        edge("pkg.m0", "pkg.m1", 9),
        edge("web", "api", None),
    ]


def test_reversing_edges_does_not_change_output() -> None:
    edges = _sample_edges()
    a = build_graph_map(result(edges, workspace=("web", "api"))).as_dict()
    b = build_graph_map(result(list(reversed(edges)), workspace=("web", "api"))).as_dict()
    assert a == b


def test_shuffled_edges_give_same_ids_labels_and_first_node() -> None:
    edges = _sample_edges()
    base = build_graph_map(result(edges)).as_dict()
    for seed in range(5):
        shuffled = edges[:]
        random.Random(seed).shuffle(shuffled)
        again = build_graph_map(result(shuffled)).as_dict()
        assert again == base
        assert again["outline"]["mermaid"].splitlines()[1].startswith("  n0[")


# --- communities ---------------------------------------------------------


def test_mutual_pair_cohesion_is_one() -> None:
    gm = build_graph_map(result([edge("a.x", "a.y"), edge("a.y", "a.x")])).as_dict()
    assert len(gm["communities"]) == 1
    assert gm["communities"][0]["cohesion"] == 1.0


def test_one_way_pair_cohesion_is_half_even_on_two_lines() -> None:
    gm = build_graph_map(result([edge("a.x", "a.y", 1), edge("a.x", "a.y", 2)])).as_dict()
    assert gm["communities"][0]["cohesion"] == 0.5


def test_star_is_one_community() -> None:
    edges = [edge(f"s.{c}", "s.hub") for c in "abcde"]
    gm = build_graph_map(result(edges)).as_dict()
    assert len(gm["communities"]) == 1
    assert gm["communities"][0]["members"] == sorted(["s.hub", *[f"s.{c}" for c in "abcde"]])
    assert gm["communities"][0]["cohesion"] == round(5 / 30, 4)


def test_pair_is_one_community() -> None:
    gm = build_graph_map(result([edge("a", "b"), edge("b", "a")])).as_dict()
    assert [c["members"] for c in gm["communities"]] == [["a", "b"]]


def test_two_bridged_cliques_are_two_communities_with_neighbor() -> None:
    def clique(prefix: str) -> list[ImportEdge]:
        names = [f"{prefix}.m{i}" for i in range(5)]
        return [edge(a, b) for a in names for b in names if a != b]

    gm = build_graph_map(result(clique("l") + clique("r") + [edge("l.m4", "r.m4")])).as_dict()
    assert [c["label"] for c in gm["communities"]] == ["l", "r"]
    first, second = gm["communities"]
    assert first["cohesion"] == second["cohesion"] == 1.0
    assert first["neighbors"] == [{"id": 1, "label": "r", "edges": 1}]
    assert second["neighbors"] == [{"id": 0, "label": "l", "edges": 1}]


def test_finish_communities_suffixes_repeated_raw_label_before_neighbors() -> None:
    rows = finish_communities(
        [["pkg.left.a", "pkg.left.b"], ["pkg.left.c", "pkg.left.d"]],
        [("pkg.left.b", "pkg.left.c")],
    )
    assert [r["label"] for r in rows] == ["pkg.left", "pkg.left (2)"]
    assert rows[0]["neighbors"] == [{"id": 1, "label": "pkg.left (2)", "edges": 1}]
    assert rows[1]["neighbors"] == [{"id": 0, "label": "pkg.left", "edges": 1}]


def test_finish_communities_third_label_gets_three() -> None:
    groups = [[f"p.q.{a}", f"p.q.{b}"] for a, b in (("a", "b"), ("c", "d"), ("e", "f"))]
    rows = finish_communities(groups, [])
    assert [r["label"] for r in rows] == ["p.q", "p.q (2)", "p.q (3)"]


def test_finish_communities_orders_by_size_then_label() -> None:
    rows = finish_communities([["z.a", "z.b"], ["a.a", "a.b", "a.c"], ["b.a", "b.b"]], [])
    assert [r["label"] for r in rows] == ["a", "b", "z"]
    assert [r["id"] for r in rows] == [0, 1, 2]


def test_finish_communities_raw_label_tie_prefers_shorter_then_alpha() -> None:
    rows = finish_communities([["b.x.one", "a.y.two"]], [])
    assert rows[0]["label"] == "a.y"
    rows = finish_communities([["q.one", "q.r.two"]], [])
    assert rows[0]["label"] == "q"


def test_finish_communities_dotless_names_are_own_parent() -> None:
    rows = finish_communities([["app/a.ts", "app/b.ts"]], [])
    assert rows[0]["label"] == "app/a"


def test_finish_communities_caps_at_thirty_and_skips_singletons() -> None:
    groups = [[f"g{i:02d}.a", f"g{i:02d}.b"] for i in range(35)] + [["solo"]]
    rows = finish_communities(groups, [])
    assert len(rows) == 30
    assert rows[-1]["id"] == 29


def test_build_notes_when_communities_exceed_cap() -> None:
    edges = [edge(f"g{i:02d}.a", f"g{i:02d}.b") for i in range(35)]
    gm = build_graph_map(result(edges)).as_dict()
    assert len(gm["communities"]) == 30
    assert "Communities kept 30 of 35." in gm["notes"]


def test_patched_propagation_reports_stop_and_outside_note() -> None:
    edges = [edge("a.x", "a.y"), edge("a.y", "a.z")]
    def identity(nodes, neighbors, **kwargs):
        return {n: n for n in nodes}, True

    with patch.object(graph_map, "propagate_labels", identity):
        gm = build_graph_map(result(edges)).as_dict()
    assert "Community partition stopped after 20 passes." in gm["notes"]
    assert gm["communities"] == []
    assert "Linked modules left outside a community: 3." in gm["notes"]


def test_converged_propagation_has_no_stop_note() -> None:
    gm = build_graph_map(result([edge("a.x", "a.y")]))
    assert "Community partition stopped after 20 passes." not in gm.notes


def test_largest_community_note_when_more_than_half() -> None:
    gm = build_graph_map(result([edge("a.x", "a.y"), edge("a.y", "a.z")]))
    assert "Largest community holds 3 of 3 linked modules." in gm.notes


def test_largest_community_note_absent_at_exactly_half() -> None:
    edges = [edge("a.x", "a.y"), edge("b.x", "b.y")]
    gm = build_graph_map(result(edges))
    assert not any(n.startswith("Largest community") for n in gm.notes)


# --- status, notes, shape ------------------------------------------------


def test_durability_gaps_copied_first_into_notes() -> None:
    gm = build_graph_map(
        result([edge("a.x", "a.y")], status=GraphStatus.PARTIAL, gaps=["grimp failed"])
    )
    assert gm.notes[0] == "grimp failed"
    assert gm.status == "partial"
    assert gm.outline.edges_kept == 1


def test_skipped_graph_has_empty_readouts_and_only_gap_notes() -> None:
    gm = build_graph_map(result([], status=GraphStatus.SKIPPED, gaps=["no python"])).as_dict()
    assert gm["status"] == "skipped"
    assert gm["notes"] == ["no python"]
    assert gm["isolatedModules"] == 0
    assert gm["communities"] == []
    assert gm["packages"]["groups"] == []
    assert gm["outline"]["edges"] == []


def test_as_dict_has_spec_keys_and_is_a_copy() -> None:
    gm = build_graph_map(result([edge("a.x", "a.y")]))
    assert isinstance(gm, GraphMap)
    data = gm.as_dict()
    assert set(data) == {"status", "notes", "isolatedModules", "outline", "packages", "communities"}
    assert set(data["outline"]) == {
        "mermaid",
        "nodesKept",
        "nodesTotal",
        "edgesKept",
        "edgesTotal",
        "edges",
    }
    assert set(data["packages"]) == {"source", "depth", "groups", "edges"}
    assert set(data["communities"][0]) == {"id", "label", "members", "cohesion", "neighbors"}
    data["notes"].append("mutated")
    data["communities"][0]["members"].append("zzz")
    again = gm.as_dict()
    assert "mutated" not in again["notes"]
    assert "zzz" not in again["communities"][0]["members"]


def test_empty_graph_is_well_formed() -> None:
    data = build_graph_map(result([])).as_dict()
    assert data["communities"] == []
    assert data["packages"]["edges"] == []
    assert data["isolatedModules"] == 0


# --- performance ---------------------------------------------------------


def test_two_hundred_chain_nodes_finish_under_a_second() -> None:
    edges = [edge(f"c.m{i:03d}", f"c.m{i + 1:03d}") for i in range(199)]
    edges += [edge(f"c.m{i:03d}", f"c.m{i + 5:03d}") for i in range(0, 190, 3)]
    start = time.perf_counter()
    gm = build_graph_map(result(edges)).as_dict()
    assert time.perf_counter() - start < 1.0
    assert gm["outline"]["nodesKept"] == 40
    assert gm["outline"]["nodesTotal"] == 200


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
