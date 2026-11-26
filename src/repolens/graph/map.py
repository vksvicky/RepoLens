"""Pure import-graph map: capped outline, package rollup, and communities.

Reads only a ``GraphResult``. No filesystem, git, process, or model access.
The three readouts are facts, never findings.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from repolens.graph.types import CycleGroup, GraphResult, GraphStatus, ImportEdge

OUTLINE_MAX_NODES = 40
OUTLINE_MAX_EDGES = 80
OUTLINE_MAX_CHARS = 8000
MIN_COMMUNITY_MEMBERS = 2
COMMUNITY_MAX = 30
COMMUNITY_MAX_PASSES = 20
PACKAGE_MAX_GROUPS = 40

OUTLINE_SHORTENED_NOTE = "Outline shortened to the 8000 character Mermaid ceiling."
PARTITION_STOPPED_NOTE = f"Community partition stopped after {COMMUNITY_MAX_PASSES} passes."
NO_PACKAGE_EDGE_NOTE = "Package rollup has no edge between groups."
_EMPTY_BODY = "flowchart LR\n  %% no module edges"


def escape_mermaid_label(name: str) -> str:
    """Make a module name safe inside a double-quoted Mermaid label."""
    text = name.replace("\r", " ").replace("\n", " ")
    return text.replace('"', "'").replace("]", ")")


def unique_pairs(edges: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    """Sorted distinct ``(importer, imported)`` pairs, self-loops dropped."""
    return sorted({(a, b) for a, b in edges if a != b})


def propagate_labels(
    nodes: list[str],
    neighbors: dict[str, list[str]],
    *,
    max_passes: int = COMMUNITY_MAX_PASSES,
) -> tuple[dict[str, str], bool]:
    """Asynchronous label propagation. Returns ``(labels, stopped_unconverged)``.

    Each label is written before the next sorted node is visited. The flag is
    True only when the final allowed pass still changed a label.
    """
    labels = {n: n for n in nodes}
    order = sorted(nodes)
    for _ in range(max_passes):
        changed = False
        for node in order:
            counts = Counter(labels[nb] for nb in neighbors.get(node, ()) if nb in labels)
            if not counts:
                continue
            best = min(counts, key=lambda lab: (-counts[lab], lab))
            if best != labels[node]:
                labels[node] = best
                changed = True
        if not changed:
            return labels, False
    return labels, max_passes > 0


def _parent(name: str) -> str:
    return name.rsplit(".", 1)[0] if "." in name else name


def _raw_label(members: Sequence[str]) -> str:
    counts = Counter(_parent(m) for m in members)
    return min(counts, key=lambda p: (-counts[p], len(p), p))


def _community_sort_key(item: tuple[int, str, str, list[str]]) -> tuple[int, str, str]:
    """Order by descending size, then label, then first member."""
    size, label, first, _members = item
    return (-size, label, first)


def finish_communities(groups: list[list[str]], pairs: list[tuple[str, str]]) -> list[dict]:
    """Label, rank, cap, id, disambiguate, and attach cohesion and neighbors."""
    uniq = unique_pairs(pairs)
    prepared = []
    for group in groups:
        members = sorted(set(group))
        if len(members) < MIN_COMMUNITY_MEMBERS:
            continue
        prepared.append((len(members), _raw_label(members), members[0], members))
    prepared.sort(key=_community_sort_key)
    kept = prepared[:COMMUNITY_MAX]

    owner: dict[str, int] = {}
    for cid, (_, _, _, members) in enumerate(kept):
        for m in members:
            owner[m] = cid

    seen: Counter[str] = Counter()
    labels: list[str] = []
    for _, raw, _, _ in kept:
        seen[raw] += 1
        labels.append(raw if seen[raw] == 1 else f"{raw} ({seen[raw]})")

    internal: Counter[int] = Counter()
    between: dict[int, Counter[int]] = {cid: Counter() for cid in range(len(kept))}
    for a, b in uniq:
        ca, cb = owner.get(a), owner.get(b)
        if ca is None or cb is None:
            continue
        if ca == cb:
            internal[ca] += 1
        else:
            between[ca][cb] += 1
            between[cb][ca] += 1

    rows: list[dict] = []
    for cid, (size, _, _, members) in enumerate(kept):
        neighbors = [
            {"id": nid, "label": labels[nid], "edges": count}
            for nid, count in between[cid].items()
        ]
        neighbors.sort(key=lambda n: (-n["edges"], n["label"]))
        rows.append(
            {
                "id": cid,
                "label": labels[cid],
                "members": members,
                "cohesion": round(internal[cid] / (size * (size - 1)), 4),
                "neighbors": neighbors,
            }
        )
    return rows


@dataclass
class OutlineResult:
    mermaid: str
    nodes_kept: int
    nodes_total: int
    edges_kept: int
    edges_total: int
    edges: list[tuple[str, str]]
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "mermaid": self.mermaid,
            "nodesKept": self.nodes_kept,
            "nodesTotal": self.nodes_total,
            "edgesKept": self.edges_kept,
            "edgesTotal": self.edges_total,
            "edges": [{"importer": a, "imported": b} for a, b in self.edges],
        }


def _render_outline(nodes: Sequence[str], edges: Sequence[tuple[str, str]]) -> str:
    if not nodes and not edges:
        return _EMPTY_BODY
    ids = {name: f"n{i}" for i, name in enumerate(sorted(nodes))}
    lines = ["flowchart LR"]
    lines += [f'  {ids[n]}["{escape_mermaid_label(n)}"]' for n in sorted(nodes)]
    lines += [f"  {ids[a]} --> {ids[b]}" for a, b in edges]
    return "\n".join(lines)


def build_outline(
    pairs: Sequence[tuple[str, str]],
    cycles: Sequence[CycleGroup],
    *,
    max_chars: int = OUTLINE_MAX_CHARS,
) -> OutlineResult:
    """Capped Mermaid outline over unique module pairs."""
    uniq = unique_pairs(pairs)
    endpoints = {n for pair in uniq for n in pair}
    in_degree = Counter(b for _, b in uniq)
    cycle_members = {m for g in cycles for m in g.modules}
    cycle_sets = [set(g.modules) for g in cycles]

    ranked = sorted(endpoints, key=lambda n: (0 if n in cycle_members else 1, -in_degree[n], n))
    position = {n: i for i, n in enumerate(ranked)}
    nodes = ranked[:OUTLINE_MAX_NODES]
    keep = set(nodes)

    def edge_key(pair: tuple[str, str]) -> tuple[int, int, str, str]:
        a, b = pair
        in_cycle = any(a in s and b in s for s in cycle_sets)
        return (0 if in_cycle else 1, min(position[a], position[b]), a, b)

    edges = sorted((p for p in uniq if p[0] in keep and p[1] in keep), key=edge_key)
    edges = edges[:OUTLINE_MAX_EDGES]

    shortened = False
    body = _render_outline(nodes, edges)
    while len(body) > max_chars and (nodes or edges):
        shortened = True
        if edges:
            edges = edges[:-1]
        else:
            nodes = nodes[:-1]
        body = _render_outline(nodes, edges)

    notes = [
        f"Outline kept {len(nodes)} of {len(endpoints)} modules "
        f"and {len(edges)} of {len(uniq)} edges."
    ]
    if shortened:
        notes.append(OUTLINE_SHORTENED_NOTE)
    return OutlineResult(
        mermaid=body,
        nodes_kept=len(nodes),
        nodes_total=len(endpoints),
        edges_kept=len(edges),
        edges_total=len(uniq),
        edges=edges,
        notes=notes,
    )


def _group_name(name: str, depth: int) -> str:
    return ".".join(name.split(".")[:depth])


def _build_packages(
    package_pairs: list[tuple[str, str]],
    module_pairs: list[tuple[str, str]],
    workspace_packages: Sequence[str],
) -> tuple[dict, list[str]]:
    notes: list[str] = []
    if workspace_packages:
        source, depth = "workspace", None
        groups = set(workspace_packages)
        pairs = set(package_pairs)
    else:
        source = "modules"
        endpoints = {n for pair in module_pairs for n in pair}
        firsts = {n.split(".")[0] for n in endpoints}
        depth = 2 if len(firsts) == 1 else 1
        groups = {_group_name(n, depth) for n in endpoints}
        pairs = {(_group_name(a, depth), _group_name(b, depth)) for a, b in module_pairs}
        pairs = {(a, b) for a, b in pairs if a != b}

    total = len(groups)
    if total > PACKAGE_MAX_GROUPS:
        in_degree = Counter(b for _, b in pairs)
        ranked = sorted(groups, key=lambda g: (-in_degree[g], g))
        groups = set(ranked[:PACKAGE_MAX_GROUPS])
        pairs = {(a, b) for a, b in pairs if a in groups and b in groups}
        notes.append(f"Package rollup kept {PACKAGE_MAX_GROUPS} of {total} groups.")
    if groups and not pairs:
        notes.append(NO_PACKAGE_EDGE_NOTE)
    return (
        {
            "source": source,
            "depth": depth,
            "groups": sorted(groups),
            "edges": [{"importer": a, "imported": b} for a, b in sorted(pairs)],
        },
        notes,
    )


def _communities(pairs: list[tuple[str, str]]) -> tuple[list[list[str]], bool, int]:
    """Return ``(groups of >=2, stopped, left_outside)`` for the undirected projection."""
    adjacency: dict[str, set[str]] = {}
    for a, b in pairs:
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)
    nodes = sorted(adjacency)
    neighbors = {n: sorted(adjacency[n]) for n in nodes}
    labels, stopped = propagate_labels(nodes, neighbors, max_passes=COMMUNITY_MAX_PASSES)
    by_label: dict[str, list[str]] = {}
    for node in nodes:
        by_label.setdefault(labels[node], []).append(node)
    groups = [sorted(g) for g in by_label.values() if len(g) >= MIN_COMMUNITY_MEMBERS]
    outside = sum(len(g) for g in by_label.values() if len(g) < MIN_COMMUNITY_MEMBERS)
    return groups, stopped, outside


@dataclass
class GraphMap:
    status: str
    notes: list[str]
    isolated_modules: int
    outline: OutlineResult
    packages: dict
    communities: list[dict]

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "notes": list(self.notes),
            "isolatedModules": self.isolated_modules,
            "outline": self.outline.as_dict(),
            "packages": {
                "source": self.packages["source"],
                "depth": self.packages["depth"],
                "groups": list(self.packages["groups"]),
                "edges": [dict(e) for e in self.packages["edges"]],
            },
            "communities": [
                {
                    **c,
                    "members": list(c["members"]),
                    "neighbors": [dict(n) for n in c["neighbors"]],
                }
                for c in self.communities
            ],
        }


def _split_edges(
    edges: Iterable[ImportEdge], workspace: frozenset[str]
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    package_edges: list[tuple[str, str]] = []
    module_edges: list[tuple[str, str]] = []
    for e in edges:
        pair = (e.importer, e.imported)
        if e.importer in workspace and e.imported in workspace:
            package_edges.append(pair)
        else:
            module_edges.append(pair)
    return unique_pairs(package_edges), unique_pairs(module_edges)


def build_graph_map(result: GraphResult) -> GraphMap:
    """Derive the outline, package rollup, and communities from ``result``."""
    notes = list(result.durability_gaps)
    status = result.status.value
    if result.status not in (GraphStatus.OK, GraphStatus.PARTIAL):
        empty = OutlineResult(_EMPTY_BODY, 0, 0, 0, 0, [])
        packages = {"source": "modules", "depth": None, "groups": [], "edges": []}
        return GraphMap(status, notes, 0, empty, packages, [])

    workspace = frozenset(result.workspace_packages)
    package_pairs, module_pairs = _split_edges(result.gated_edges, workspace)
    endpoints = {n for pair in module_pairs for n in pair}

    for name in sorted(workspace & endpoints):
        notes.append(f"Workspace package name also appears on a module edge: {name}.")

    outline = build_outline(module_pairs, result.cycles)
    notes.extend(outline.notes)

    packages, package_notes = _build_packages(
        package_pairs, module_pairs, result.workspace_packages
    )
    notes.extend(package_notes)

    isolated = max(0, len(result.module_names) - len(endpoints))
    if isolated > 0:
        notes.append(f"Isolated modules: {isolated}.")

    groups, stopped, outside = _communities(module_pairs)
    communities = finish_communities(groups, module_pairs)
    if outside > 0:
        notes.append(f"Linked modules left outside a community: {outside}.")
    if stopped:
        notes.append(PARTITION_STOPPED_NOTE)
    if len(groups) > COMMUNITY_MAX:
        notes.append(f"Communities kept {COMMUNITY_MAX} of {len(groups)}.")
    if communities:
        largest = len(communities[0]["members"])
        if largest * 2 > len(endpoints):
            notes.append(f"Largest community holds {largest} of {len(endpoints)} linked modules.")

    return GraphMap(status, notes, isolated, outline, packages, communities)


def attach_graph_map(report: object, result: GraphResult | None) -> None:
    """Set ``report.graphMap`` from an ok or partial graph, else clear it."""
    if result is None or result.status not in {GraphStatus.OK, GraphStatus.PARTIAL}:
        report.graphMap = None  # type: ignore[attr-defined]
        return
    report.graphMap = build_graph_map(result).as_dict()  # type: ignore[attr-defined]


def graph_map_markdown(report: Any) -> list[str]:
    """Markdown lines for the ``## Graph map`` section, or ``[]`` without a map."""
    data = getattr(report, "graphMap", None)
    if not data:
        return []
    lines = [
        "## Graph map",
        "",
        "Facts from the import graph: a capped outline, a package rollup, and communities. "
        "They are not findings and do not change severity.",
        "",
    ]
    mermaid = (data.get("outline") or {}).get("mermaid")
    if mermaid:
        lines += ["```mermaid", mermaid, "```", ""]
    packages = data.get("packages") or {}
    pkg_edges = packages.get("edges") or []
    if pkg_edges:
        lines += ["### Package edges", ""]
        lines += [f"- {e['importer']} -> {e['imported']}" for e in pkg_edges]
        lines.append("")
    communities = data.get("communities") or []
    if communities:
        lines += ["### Communities", ""]
        for c in communities:
            lines.append(
                f"- {c['label']}: {len(c['members'])} modules, cohesion {c['cohesion']}"
            )
        lines.append("")
    notes = data.get("notes") or []
    if notes:
        lines += ["### Notes", ""]
        lines += [f"- {n}" for n in notes]
        lines.append("")
    return lines
