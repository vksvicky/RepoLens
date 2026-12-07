"""Inline SVG for a change-set strip and a cycle cut. No network."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from html import escape
from pathlib import Path

FILL_TEST = "#dcfce7"
FILL_GAP = "#b45309"
FILL_CHANGED = "#dbeafe"
FILL_CALLER = "#e2e8f0"
FILL_COMPANION = "#fef3c7"
STROKE_CHANGED = "#2563eb"
STROKE_P1 = "#dc2626"
STROKE_P2 = "#d97706"
STROKE_CALLER = "#64748b"
STROKE_TEST = "#15803d"
CYCLE_CAPTION = "One candidate cut. The architecture still chooses which edge to break."

_NODE_W = 140
_NODE_H = 28
_COL_GAP = 88
_ROW_GAP = 10
_PAD = 16
_LABEL_LIMIT = 22
_CALLER_LIMIT = 4
_TEST_LIMIT = 2
_COMPANION_LIMIT = 2
_NEIGHBOR_LIMIT = 8
_STRIP_LIMIT = 3
_CAPTION_BAND = 18
_RANK_P2 = 1
_RANK_P1 = 2
_MARKER = (
    '<defs><marker id="{marker}" viewBox="0 0 10 10" refX="9" refY="5" '
    'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
    '<path d="M 0 0 L 10 5 L 0 10 z" fill="CanvasText"/></marker></defs>'
)


def change_figures(block: dict[str, object], issues: Sequence[object]) -> str:
    """One strip per drawn file. An empty selection draws nothing."""
    return "".join(
        _strip(path, block, issues, index)
        for index, path in enumerate(_diagram_paths(block))
    )


def cycle_figure(cut: dict[str, object]) -> str:
    """The modules on the stored cut, with the candidate-cut caption."""
    edges = [
        (str(edge["importer"]), str(edge["imported"]))
        for edge in cut.get("edges") or []
        if isinstance(edge, dict)
    ]
    names = sorted({name for pair in edges for name in pair})
    if not names:
        return ""
    width = _PAD + _PAD + len(names) * _NODE_W + max(0, len(names) - 1) * _COL_GAP
    height = _PAD + _PAD + _NODE_H + _CAPTION_BAND
    positions = {
        name: (_PAD + index * (_NODE_W + _COL_GAP), _PAD + _CAPTION_BAND)
        for index, name in enumerate(names)
    }
    parts = [
        f'<figure class="cycle-cut"><figcaption>{escape(CYCLE_CAPTION)}</figcaption>',
        (
            f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            'role="img">'
        ),
        _MARKER.format(marker="cycle-cut"),
    ]
    for importer, imported in edges:
        parts.append(_arrow(positions[importer], positions[imported], "cycle-cut", ""))
    for name, (x_pos, y_pos) in positions.items():
        parts.append(
            _box(name, x_pos, y_pos, fill="#f8fafc", stroke=STROKE_CHANGED, role="cycle")
        )
    parts.append("</svg></figure>")
    return "".join(parts)


def butterfly_figure(block: object) -> str:
    """One strip: callers, the function, callees. Depth 2 is labeled."""
    function = str(getattr(block, "function", "") or "")
    callers = list(getattr(block, "callers", []) or [])[:_CALLER_LIMIT]
    callees = list(getattr(block, "callees", []) or [])[:_CALLER_LIMIT]
    if not function or (not callers and not callees):
        return ""
    rows = max(len(callers), len(callees), 1)
    center_x = _PAD + _NODE_W + _COL_GAP
    right_x = center_x + _NODE_W + _COL_GAP
    height = _PAD + _PAD + rows * _NODE_H + max(0, rows - 1) * _ROW_GAP
    center_y = _PAD + (height - _PAD - _PAD - _NODE_H) / 2
    width = right_x + _NODE_W + _PAD if callees else center_x + _NODE_W + _PAD
    if not callers:
        center_x = _PAD
        right_x = center_x + _NODE_W + _COL_GAP
        width = right_x + _NODE_W + _PAD if callees else center_x + _NODE_W + _PAD
    parts = [
        '<figure class="butterfly">',
        (
            f'<svg viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
            f'height="{height:.0f}" role="img">'
        ),
        _MARKER.format(marker="butterfly"),
        _box(
            function,
            center_x,
            center_y,
            fill=FILL_CHANGED,
            stroke=STROKE_CHANGED,
            role="function",
        ),
    ]
    for index, row in enumerate(callers):
        y_pos = _PAD + index * (_NODE_H + _ROW_GAP)
        label = _depth_label(row)
        parts.append(
            _box(
                label,
                _PAD,
                y_pos,
                fill=FILL_CALLER,
                stroke=STROKE_CALLER,
                role="caller",
            )
        )
        parts.append(
            _arrow(
                (_PAD + _NODE_W, y_pos),
                (center_x, center_y),
                "butterfly",
                "",
                ends=("caller", "function"),
            )
        )
    for index, row in enumerate(callees):
        y_pos = _PAD + index * (_NODE_H + _ROW_GAP)
        label = _depth_label(row)
        parts.append(
            _box(label, right_x, y_pos, fill="#f8fafc", stroke=STROKE_CHANGED, role="callee")
        )
        parts.append(
            _arrow(
                (center_x + _NODE_W, center_y),
                (right_x, y_pos),
                "butterfly",
                "",
                ends=("function", "callee"),
            )
        )
    parts.append("</svg></figure>")
    return "".join(parts)


def _depth_label(row: object) -> str:
    name = str(getattr(row, "name", ""))
    if getattr(row, "depth", 1) == 2:
        return f"{name} (2)"
    return name


def _diagram_paths(block: dict[str, object]) -> list[str]:
    callout = [str(path) for path in block.get("callersWithoutTests") or []]
    if callout:
        return callout[:_STRIP_LIMIT]
    if "diagramFocus" in block:
        focus = block.get("diagramFocus")
        return [str(focus)] if focus else []
    counts = Counter(
        str(row.get("changed"))
        for row in _rows(block, "callers")
        if row.get("changed")
    )
    if not counts:
        return []
    return [min(counts, key=lambda path: (-counts[path], path))]


def _strip(path: str, block: dict[str, object], issues: Sequence[object], index: int) -> str:
    left, companions = _strip_columns(block, path)
    rows = max(len(left), len(companions), 1)
    center_x = _PAD + _NODE_W + _COL_GAP
    right_x = center_x + _NODE_W + _COL_GAP
    height = _PAD + _PAD + rows * _NODE_H + max(0, rows - 1) * _ROW_GAP
    center_y = _PAD + (height - _PAD - _PAD - _NODE_H) / 2
    width = (right_x + _NODE_W + _PAD) if companions else (center_x + _NODE_W + _PAD)
    marker = f"change-impact-{index}"
    parts = [
        '<figure class="change-impact">',
        (
            f'<svg viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
            f'height="{height:.0f}" role="img">'
        ),
        _MARKER.format(marker=marker),
        _box(
            path,
            center_x,
            center_y,
            fill=FILL_CHANGED,
            stroke=_border(issues, path),
            role="changed",
        ),
        *_left_marks(left, center_x, center_y, marker),
        *_companion_marks(companions, center_x, center_y, right_x, marker),
        "</svg></figure>",
    ]
    return "".join(parts)


def _strip_columns(
    block: dict[str, object], path: str
) -> tuple[list[tuple[str, str]], list[dict[str, object]]]:
    callers = _matched(block, "callers", "changed", path)[:_CALLER_LIMIT]
    tests = _matched(block, "tests", "changed", path)[:_TEST_LIMIT]
    companions = _matched(block, "missingCompanions", "with", path)[:_COMPANION_LIMIT]
    while len(callers) + len(tests) + len(companions) > _NEIGHBOR_LIMIT:
        if companions:
            companions.pop()
        elif callers:
            callers.pop()
        else:
            tests.pop()
    left: list[tuple[str, str]] = [("caller", str(row["path"])) for row in callers]
    left.extend(("test", str(row["path"])) for row in tests)
    if not tests:
        left.append(("gap", "0 tests"))
    return left, companions


def _left_marks(
    left: list[tuple[str, str]], center_x: float, center_y: float, marker: str
) -> list[str]:
    parts: list[str] = []
    for row_index, (role, label) in enumerate(left):
        y_pos = _PAD + row_index * (_NODE_H + _ROW_GAP)
        if role == "gap":
            parts.append(
                f'<text class="gap" x="{_PAD}" y="{y_pos + _NODE_H - 10}" fill="{FILL_GAP}">'
                "0 tests</text>"
            )
            continue
        fill = FILL_TEST if role == "test" else FILL_CALLER
        stroke = STROKE_TEST if role == "test" else STROKE_CALLER
        parts.append(_box(label, _PAD, y_pos, fill=fill, stroke=stroke, role=role))
        parts.append(
            _arrow(
                (_PAD + _NODE_W, y_pos),
                (center_x, center_y),
                marker,
                _arrow_label(role),
                ends=(role, "changed"),
            )
        )
    return parts


def _companion_marks(
    companions: list[dict[str, object]],
    center_x: float,
    center_y: float,
    right_x: float,
    marker: str,
) -> list[str]:
    parts: list[str] = []
    for row_index, row in enumerate(companions):
        y_pos = _PAD + row_index * (_NODE_H + _ROW_GAP)
        parts.append(
            _box(
                str(row["path"]),
                right_x,
                y_pos,
                fill=FILL_COMPANION,
                stroke=STROKE_P2,
                role="companion",
            )
        )
        parts.append(
            _arrow(
                (center_x + _NODE_W, center_y),
                (right_x, y_pos),
                marker,
                f"co-change {row.get('sharedCommits', '')}",
                dashed=True,
                ends=("changed", "companion"),
            )
        )
    return parts


def _matched(
    block: dict[str, object], key: str, field: str, path: str
) -> list[dict[str, object]]:
    return [row for row in _rows(block, key) if row.get(field) == path]


def _rows(block: dict[str, object], key: str) -> list[dict[str, object]]:
    value = block.get(key) or []
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, dict)]


def _border(issues: Sequence[object], path: str) -> str:
    rank = 0
    for issue in issues:
        if getattr(issue, "file", None) != path:
            continue
        priority = getattr(issue, "priority", "")
        if priority == "P1":
            rank = max(rank, _RANK_P1)
        elif priority == "P2":
            rank = max(rank, _RANK_P2)
    if rank == _RANK_P1:
        return STROKE_P1
    if rank == _RANK_P2:
        return STROKE_P2
    return STROKE_CHANGED


def _arrow_label(role: str) -> str:
    if role == "test":
        return "tests"
    return "imports"


def _box(path: str, x_pos: float, y_pos: float, *, fill: str, stroke: str, role: str) -> str:
    short = Path(path).name
    if len(short) > _LABEL_LIMIT:
        short = short[: _LABEL_LIMIT - 1] + "…"
    return (
        f'<g><title>{escape(path)}</title>'
        f'<rect class="{role}" x="{x_pos:.0f}" y="{y_pos:.0f}" width="{_NODE_W}" '
        f'height="{_NODE_H}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
        f'<text x="{x_pos + 8:.0f}" y="{y_pos + 18:.0f}" font-size="12">{escape(short)}</text>'
        "</g>"
    )


def _half(value: float) -> float:
    return value / 2


def _arrow(
    start: tuple[float, float],
    end: tuple[float, float],
    marker: str,
    label: str,
    *,
    dashed: bool = False,
    ends: tuple[str, str] = ("caller", "changed"),
) -> str:
    origin, dest = ends
    x1, y1 = start[0], start[1] + _half(_NODE_H)
    x2, y2 = end[0], end[1] + _half(_NODE_H)
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    text = ""
    if label:
        text = (
            f'<text x="{_half(x1 + x2):.0f}" y="{_half(y1 + y2) - 4:.0f}" '
            f'font-size="11" text-anchor="middle">{escape(label)}</text>'
        )
    return (
        f'<path data-from="{origin}" data-to="{dest}" d="M {x1:.0f} {y1:.0f} '
        f'L {x2:.0f} {y2:.0f}" fill="none" stroke="CanvasText"{dash} '
        f'marker-end="url(#{marker})"/>{text}'
    )
