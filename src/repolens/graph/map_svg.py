"""Draw a graph map as inline SVG. No Mermaid runtime and no network."""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

_NODE_W = 168
_NODE_H = 32
_COL_GAP = 64
_ROW_GAP = 14
_PAD = 16
_TEXT_PAD = 10
_LABEL_LIMIT = 22
_HALF = 2
_MARKER = (
    '<defs><marker id="{marker}" viewBox="0 0 10 10" refX="9" refY="5" '
    'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
    '<path d="M 0 0 L 10 5 L 0 10 z" fill="CanvasText"/></marker></defs>'
)


def graph_svg(
    nodes: Sequence[str],
    edges: Sequence[tuple[str, str]],
    *,
    title: str,
) -> str:
    """One scrolling figure. An empty node list draws nothing."""
    ordered = list(dict.fromkeys(nodes))
    if not ordered:
        return ""
    pairs = _unique_edges(ordered, edges)
    pos = _positions(ordered, pairs)
    width, height = _canvas(pos)
    marker = _marker_id(title)
    parts = [
        f'<figure class="graph-map"><figcaption>{escape(title)}</figcaption>',
        (
            f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'role="img">'
        ),
        f"<title>{escape(title)}</title>",
        _MARKER.format(marker=marker),
    ]
    parts.extend(_edge_paths(pairs, pos, marker))
    parts.extend(_boxes(ordered, pos))
    parts.append("</svg></figure>")
    return "".join(parts)


def _unique_edges(
    nodes: Sequence[str],
    edges: Sequence[tuple[str, str]],
) -> list[tuple[str, str]]:
    present = set(nodes)
    seen: set[tuple[str, str]] = set()
    pairs: list[tuple[str, str]] = []
    for src, dst in edges:
        pair = (src, dst)
        if src not in present or dst not in present or src == dst or pair in seen:
            continue
        seen.add(pair)
        pairs.append(pair)
    return pairs


def _layers(nodes: Sequence[str], edges: Sequence[tuple[str, str]]) -> list[list[str]]:
    outgoing: dict[str, list[str]] = {name: [] for name in nodes}
    indeg = {name: 0 for name in nodes}
    for src, dst in edges:
        outgoing[src].append(dst)
        indeg[dst] += 1
    remaining = set(nodes)
    layers: list[list[str]] = []
    while remaining:
        ready = [name for name in nodes if name in remaining and indeg[name] == 0]
        if not ready:
            ready = [min(remaining)]
        for name in ready:
            remaining.remove(name)
            for nxt in outgoing[name]:
                if nxt in remaining:
                    indeg[nxt] -= 1
        layers.append(ready)
    return layers


def _positions(
    nodes: Sequence[str],
    edges: Sequence[tuple[str, str]],
) -> dict[str, tuple[int, int]]:
    pos: dict[str, tuple[int, int]] = {}
    for col, layer in enumerate(_layers(nodes, edges)):
        x = _PAD + col * (_NODE_W + _COL_GAP)
        for row, name in enumerate(layer):
            pos[name] = (x, _PAD + row * (_NODE_H + _ROW_GAP))
    return pos


def _canvas(pos: dict[str, tuple[int, int]]) -> tuple[int, int]:
    right = max(x for x, _y in pos.values()) + _NODE_W + _PAD
    bottom = max(y for _x, y in pos.values()) + _NODE_H + _PAD
    return right, bottom


def _center_y(top: int) -> int:
    return top + _NODE_H // _HALF


def _edge_paths(
    edges: Sequence[tuple[str, str]],
    pos: dict[str, tuple[int, int]],
    marker: str,
) -> list[str]:
    paths: list[str] = []
    for src, dst in edges:
        x1, y1 = pos[src]
        x2, y2 = pos[dst]
        start_x = x1 + _NODE_W
        start_y = _center_y(y1)
        end_x = x2
        end_y = _center_y(y2)
        if x2 > x1:
            bend = (start_x + end_x) // _HALF
            path = f"M {start_x} {start_y} C {bend} {start_y}, {bend} {end_y}, {end_x} {end_y}"
        else:
            drop = max(y1, y2) + _NODE_H + _ROW_GAP
            path = (
                f"M {start_x} {start_y} C {start_x} {drop}, {end_x} {drop}, {end_x} {end_y}"
            )
        paths.append(
            f'<path d="{path}" fill="none" stroke="CanvasText" stroke-width="1.5" '
            f'marker-end="url(#{marker})"/>'
        )
    return paths


def _boxes(nodes: Sequence[str], pos: dict[str, tuple[int, int]]) -> list[str]:
    boxes: list[str] = []
    for name in nodes:
        x, y = pos[name]
        boxes.append(
            f'<g><title>{escape(name)}</title>'
            f'<rect x="{x}" y="{y}" width="{_NODE_W}" height="{_NODE_H}" rx="8" '
            'fill="color-mix(in srgb, CanvasText 10%, Canvas)" stroke="CanvasText"/>'
            f'<text x="{x + _TEXT_PAD}" y="{_center_y(y)}" dominant-baseline="middle" '
            f'fill="CanvasText" font-size="12">{escape(_visible(name))}</text></g>'
        )
    return boxes


def _visible(name: str) -> str:
    if len(name) <= _LABEL_LIMIT:
        return name
    return name[: _LABEL_LIMIT - 1] + "…"


def _marker_id(title: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in title).strip("-")
    return f"arrow-{cleaned or 'graph'}"
