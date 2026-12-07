"""Pure graph map: outline, package rollup, communities."""

from __future__ import annotations

import random

from repolens.graph import map as graph_map
from repolens.graph.map import (
    build_graph_map,
    build_outline,
    escape_mermaid_label,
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
