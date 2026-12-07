"""Graph map communities and the chain-size check."""

from __future__ import annotations

import time
from unittest.mock import patch

from repolens.graph import map as graph_map
from repolens.graph.map import (
    GraphMap,
    build_graph_map,
    finish_communities,
)
from repolens.graph.types import (
    CycleGroup,
    EdgeKind,
    GraphResult,
    GraphStatus,
    ImportEdge,
    ImportScope,
)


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


