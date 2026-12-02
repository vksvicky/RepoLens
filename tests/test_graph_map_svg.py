"""Pictures for the graph map. No Mermaid runtime."""

from __future__ import annotations

from repolens.graph.map_svg import graph_svg


def test_two_modules_and_one_edge_draw_both_labels() -> None:
    picture = graph_svg(
        ["app.left", "app.right"],
        [("app.left", "app.right")],
        title="Dependency outline",
    )
    assert "<svg" in picture
    assert "app.left" in picture
    assert "app.right" in picture
    assert "<path" in picture


def test_empty_graph_draws_nothing() -> None:
    assert graph_svg([], [], title="Dependency outline") == ""


def test_a_cycle_still_draws_both_nodes() -> None:
    picture = graph_svg(["a", "b"], [("a", "b"), ("b", "a")], title="Cycle")
    assert picture.count("<rect") == 2


def test_a_quote_in_a_label_is_escaped() -> None:
    picture = graph_svg(['say "hi"'], [], title="Quoted")
    assert "&quot;" in picture
    assert 'say "hi"' not in picture


def test_a_node_with_no_edge_is_still_drawn() -> None:
    picture = graph_svg(["alone"], [], title="Isolate")
    assert "alone" in picture
    assert "marker-end" not in picture
