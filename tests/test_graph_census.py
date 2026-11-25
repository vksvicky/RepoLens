from repolens.config import GraphConfig
from repolens.graph.merge import merge_graph_results
from repolens.graph.types import GraphResult, GraphStatus


def test_merge_keeps_isolates_and_drops_workspace_names() -> None:
    merged = merge_graph_results(
        [
            GraphResult(
                status=GraphStatus.OK,
                module_names=("pkg.a", "pkg.b", "pkg.lonely"),
                module_count=3,
            ),
            GraphResult(
                status=GraphStatus.OK,
                workspace_packages=("web", "api"),
                module_names=(),
                module_count=99,
                packages=["web", "api"],
            ),
        ],
        config=GraphConfig(),
    )
    assert merged.workspace_packages == ("web", "api")
    assert merged.module_names == ("pkg.a", "pkg.b", "pkg.lonely")
    assert merged.module_count == 3
