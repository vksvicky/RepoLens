"""Merge multiple GraphResult edge lists and recompute SCCs once."""

from __future__ import annotations

from repolens.config import GraphConfig
from repolens.graph.build import _passes_gate
from repolens.graph.cycles import cyclicity, strongly_connected_components
from repolens.graph.types import (
    CycleGroup,
    GraphResult,
    GraphStatus,
    ImportEdge,
)


def _unique_edges(
    parts: list[GraphResult],
) -> tuple[list[ImportEdge], list[str], list[str]]:
    edges: list[ImportEdge] = []
    seen: set[tuple[str, str, int]] = set()
    gaps: list[str] = []
    packages: list[str] = []
    for part in parts:
        packages.extend(part.packages)
        gaps.extend(part.durability_gaps)
        for edge in part.edges:
            key = (edge.importer, edge.imported, edge.line or 0)
            if key in seen:
                continue
            seen.add(key)
            edges.append(edge)
    return edges, gaps, packages


def _cycle_groups(gated: list[ImportEdge]) -> tuple[list[CycleGroup], list[list[str]]]:
    pairs = [(edge.importer, edge.imported) for edge in gated]
    cyclic = [scc for scc in strongly_connected_components(pairs) if len(scc) >= 2]
    cycles: list[CycleGroup] = []
    for scc in cyclic:
        scc_set = set(scc)
        representative = next(
            (
                edge
                for edge in gated
                if edge.importer in scc_set and edge.imported in scc_set
            ),
            None,
        )
        cycles.append(CycleGroup(modules=scc, representative_edge=representative))
    return cycles, cyclic


def _status_without_edges(parts: list[GraphResult], gaps: list[str]) -> GraphStatus:
    statuses = {part.status for part in parts}
    if any(part.status is GraphStatus.FAILED for part in parts):
        return GraphStatus.FAILED
    if statuses <= {GraphStatus.SKIPPED}:
        return GraphStatus.SKIPPED
    if GraphStatus.OK in statuses or GraphStatus.PARTIAL in statuses:
        return GraphStatus.PARTIAL if gaps else GraphStatus.OK
    if gaps:
        return GraphStatus.PARTIAL
    return GraphStatus.SKIPPED


def _status_with_edges(parts: list[GraphResult], gaps: list[str]) -> GraphStatus:
    any_failed = any(part.status is GraphStatus.FAILED for part in parts)
    if gaps or any_failed or GraphStatus.PARTIAL in {part.status for part in parts}:
        return GraphStatus.PARTIAL
    return GraphStatus.OK


def _merged_module_names(
    parts: list[GraphResult], workspace_packages: tuple[str, ...]
) -> list[str]:
    seen: set[str] = set()
    names: list[str] = []
    for part in parts:
        for name in part.module_names:
            if name in workspace_packages or name in seen:
                continue
            seen.add(name)
            names.append(name)
    return names


def merge_graph_results(parts: list[GraphResult], *, config: GraphConfig) -> GraphResult:
    edges, gaps, packages = _unique_edges(parts)
    if not parts:
        return GraphResult(status=GraphStatus.SKIPPED, durability_gaps=["graph: empty"])

    gated = [edge for edge in edges if _passes_gate(edge, config)]
    cycles, cyclic = _cycle_groups(gated)
    workspace_packages = tuple(
        dict.fromkeys(name for part in parts for name in part.workspace_packages)
    )
    module_names = _merged_module_names(parts, workspace_packages)
    return GraphResult(
        status=(
            _status_with_edges(parts, gaps) if edges else _status_without_edges(parts, gaps)
        ),
        packages=list(dict.fromkeys(packages)),
        edges=edges,
        gated_edges=gated,
        cycles=cycles,
        cyclicity=cyclicity(cyclic),
        module_names=tuple(module_names),
        workspace_packages=workspace_packages,
        module_count=len(module_names),
        durability_gaps=gaps,
    )
