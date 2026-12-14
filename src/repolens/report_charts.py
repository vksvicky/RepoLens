"""Small static SVG charts for the HTML report. No script. No network.

The pictures restate numbers the report already printed. They do not change
severity counts or the gate.
"""

from __future__ import annotations

from html import escape

from repolens.schema import ComplexityBlock, ComplexityHotspot, CoverageBlock, FindingReport

_WIDTH = 640
_PLOT = 400
_PAD = 12
_SWATCH = 10
_SWATCH_GAP = 4
_LEGEND_ITEM_GAP = 8
_LEGEND_CHAR_W = 7
_BAND_LABEL_W = 108
_VALUE_GAP = 8
_HOTSPOT_TOP = 8
_ROW = 16
_TEXT_DY = 11
_NAME_CHAR_W = 8
_VALUE_COL = 72
_ANSWERED = "#2f6f4e"
_SCOPE = "#cbd5e1"
_OPEN = "#c45c00"
_TRACK = "#e2e8f0"
_DIFF = "#2563eb"
_BAR = "#64748b"
_LINE = "#b00020"
_INK = "CanvasText"
_HOTSPOTS = 8
_BANDS = (
    ("sec.", "Security", "security"),
    ("rel.", "Reliability", "reliability"),
    ("arch.", "Architecture", "architecture"),
)


def coverage_figure(report: FindingReport) -> str:
    """Segmented checklist bar plus one slim bar per band that has questions."""
    coverage = report.coverage
    if coverage is None:
        return ""
    answered = len(coverage.covered)
    skipped = len(coverage.na)
    missed = len(coverage.missed)
    total = answered + skipped + missed
    if total == 0:
        return ""
    done = answered + skipped
    percent = round(100 * done / total)
    bands = [
        (label, key, *_band_tally(coverage, prefix))
        for prefix, label, key in _BANDS
    ]
    bands = [row for row in bands if row[2] + row[3] + row[4] > 0]
    height = 46 + 20 * len(bands)
    parts = [
        _open(height),
        *_segments(answered, skipped, missed, total),
        *_legend(),
    ]
    for index, (label, key, band_answered, band_skipped, band_missed) in enumerate(bands):
        parts.append(_band(index, label, key, band_answered, band_skipped, band_missed))
    parts.append("</svg>")
    caption = (
        f"{done}/{total} ({percent}%). Answered, out of scope, and not answered. "
        "Each band counts answered and out of scope together. Not a safety score."
    )
    label = escape(caption)
    return (
        '<figure class="chart coverage-bars">'
        f"<figcaption>{label}</figcaption>"
        f"{''.join(parts)}</figure>"
    )


def complexity_figure(report: FindingReport) -> str:
    """Horizontal cognitive bars for the first eight hotspots, with the threshold."""
    block = report.complexity
    if block is None or not block.hotspots:
        return ""
    rows = list(block.hotspots[:_HOTSPOTS])
    changed = _changed_paths(report)
    line = block.cognitiveHigh
    peak = max([row.cognitive for row in rows] + [line])
    height = _HOTSPOT_TOP + _ROW * len(rows)
    label_w = max(len(row.function) for row in rows) * _NAME_CHAR_W
    plot_x = _PAD + label_w + _VALUE_GAP
    parts = [_open(height, _complexity_width(label_w))]
    line_x = plot_x + int(line / peak * _PLOT)
    parts.append(
        f'<line data-threshold="{line}" x1="{line_x}" y1="4" '
        f'x2="{line_x}" y2="{height - 4}" stroke="{_LINE}" stroke-width="1"/>'
    )
    for index, row in enumerate(rows):
        parts.append(_hotspot(index, row, peak, plot_x, changed))
    parts.append("</svg>")
    caption = _complexity_caption(block)
    return (
        '<figure class="chart complexity-bars">'
        f"<figcaption>{escape(caption)}</figcaption>"
        f"{''.join(parts)}</figure>"
    )


def _complexity_caption(block: ComplexityBlock) -> str:
    return (
        f"Hotspot limit (complexity.hotspot_limit) = {block.hotspotLimit}. "
        f"Sent to the model (complexity.top_n_ai_explanations) = {block.topNAiExplanations}. "
        "The vertical line is the cognitive High cutoff "
        f"(complexity.cognitive_high) = {block.cognitiveHigh}. "
        "Cyclomatic High cutoff "
        f"(complexity.cyclomatic_high) = {block.cyclomaticHigh}. "
        "Bar length is cognitive complexity. "
        "The numbers beside each bar are cyclomatic / cognitive. "
        "A blue bar is a file in this diff."
    )


def _open(height: int, width: int = _WIDTH) -> str:
    return (
        f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        'role="img">'
    )


def _complexity_width(label_w: int) -> int:
    return _PAD + label_w + _VALUE_GAP + _PLOT + _VALUE_GAP + _VALUE_COL + _PAD


def _segments(answered: int, skipped: int, missed: int, total: int) -> list[str]:
    counts = (answered, skipped, missed)
    colors = (_ANSWERED, _SCOPE, _OPEN)
    names = ("answered", "out-of-scope", "not-answered")
    widths = _spans(counts, total, _PLOT)
    parts: list[str] = []
    cursor = _PAD
    for name, color, width in zip(names, colors, widths, strict=True):
        if width <= 0:
            continue
        parts.append(
            f'<rect data-part="{name}" x="{cursor}" y="4" width="{width}" height="14" '
            f'fill="{color}"/>'
        )
        cursor += width
    return parts


def _legend() -> list[str]:
    items = (
        ("Closed", _ANSWERED),
        ("Out of scope", _SCOPE),
        ("Open", _OPEN),
    )
    parts: list[str] = []
    cursor = _PAD
    for label, color in items:
        parts.append(
            f'<rect x="{cursor}" y="26" width="{_SWATCH}" height="{_SWATCH}" fill="{color}"/>'
        )
        parts.append(
            f'<text x="{cursor + _SWATCH + _SWATCH_GAP}" y="36" fill="{_INK}" '
            f'font-size="12">{escape(label)}</text>'
        )
        cursor += _SWATCH + _SWATCH_GAP + _LEGEND_ITEM_GAP + len(label) * _LEGEND_CHAR_W
    return parts


def _band(
    index: int,
    label: str,
    key: str,
    answered: int,
    skipped: int,
    missed: int,
) -> str:
    total = answered + skipped + missed
    done_count = answered + skipped
    y_pos = 46 + index * 20
    done = _PLOT * done_count // total
    bar_x = _PAD + _BAND_LABEL_W
    parts = [
        f'<g data-band="{key}" data-count="{done_count}/{total}">',
        (
            f'<text x="{_PAD}" y="{y_pos + _TEXT_DY + 1}" fill="{_INK}" font-size="12">'
            f"{escape(label)}</text>"
        ),
        f'<rect x="{bar_x}" y="{y_pos}" width="{_PLOT}" height="10" fill="{_TRACK}"/>',
    ]
    if done > 0:
        parts.append(
            f'<rect x="{bar_x}" y="{y_pos}" width="{done}" height="10" fill="{_ANSWERED}"/>'
        )
    parts.append(
        f'<text x="{bar_x + _PLOT + _VALUE_GAP}" y="{y_pos + _TEXT_DY}" fill="{_INK}" '
        f'font-size="12">{done_count}/{total}</text></g>'
    )
    return "".join(parts)


def _band_tally(coverage: CoverageBlock, prefix: str) -> tuple[int, int, int]:
    covered = [cid for cid in coverage.covered if cid.startswith(prefix)]
    skipped = [cid for cid in coverage.na if cid.startswith(prefix)]
    missed = [cid for cid in coverage.missed if cid.startswith(prefix)]
    return len(covered), len(skipped), len(missed)


def _hotspot(
    index: int,
    row: ComplexityHotspot,
    peak: int,
    plot_x: int,
    changed: set[str],
) -> str:
    y_pos = _HOTSPOT_TOP + index * _ROW
    width = int(row.cognitive / peak * _PLOT)
    in_diff = _norm(row.file) in changed
    fill = _DIFF if in_diff else _BAR
    diff = ' data-diff="yes"' if in_diff else ""
    name = escape(row.function, quote=True)
    label = escape(row.function)
    return (
        f'<g data-hotspot="{name}"{diff}>'
        f'<title>{escape(row.function)} {row.cyclomatic} / {row.cognitive}</title>'
        f'<text x="{_PAD}" y="{y_pos + _TEXT_DY}" fill="{_INK}" font-size="12">{label}</text>'
        f'<rect x="{plot_x}" y="{y_pos}" width="{width}" height="10" fill="{fill}"/>'
        f'<text x="{plot_x + _PLOT + _VALUE_GAP}" y="{y_pos + _TEXT_DY}" fill="{_INK}" '
        f'font-size="12">{row.cyclomatic} / {row.cognitive}</text></g>'
    )


def _spans(counts: tuple[int, ...], total: int, width: int) -> list[int]:
    widths = [width * count // total for count in counts]
    leftover = width - sum(widths)
    for index in range(len(widths) - 1, -1, -1):
        if counts[index] and leftover:
            widths[index] += leftover
            break
    return widths


def _changed_paths(report: FindingReport) -> set[str]:
    block = report.whatBreaks
    if not isinstance(block, dict):
        return set()
    paths = block.get("changeSet") or []
    if not isinstance(paths, list):
        return set()
    return {_norm(str(path)) for path in paths}


def _norm(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")

