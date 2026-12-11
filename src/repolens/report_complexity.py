"""Complexity section: the active cutoff sits beside each number."""

from __future__ import annotations

from repolens.complexity.thresholds import (
    COGNITIVE_CLEAN_MAX,
    COGNITIVE_MEDIUM_MAX,
    CYCLO_CLEAN_MAX,
    CYCLO_MEDIUM_MAX,
    band_for_scores,
)
from repolens.schema import ComplexityBlock, ComplexityHotspot, FindingReport

_MEDIUM_NOTE = "Informational — does not enter Plan to fix or fail gate"
_FOOTNOTE = (
    "_Deterministic McCabe + cognitive complexity — not a Sonar server "
    "or architecture certification. LLM refactor detail is capped separately "
    "(default top 5)._"
)


def _split_counts(block: ComplexityBlock) -> tuple[int, int]:
    """Medium and high counts. An older block stored only the sum."""
    if block.mediumCount or block.highCount:
        return block.mediumCount, block.highCount
    over = (
        block.maxCyclomatic > CYCLO_MEDIUM_MAX or block.maxCognitive > COGNITIVE_MEDIUM_MAX
    )
    if over:
        return 0, block.issueCount
    return block.issueCount, 0


def _cutoff_rule(value: int, limit: int) -> str:
    mark = "Pass" if value <= limit else "Above"
    return f"High cutoff > {limit} ({mark})"


def _medium_metric() -> str:
    return (
        f"Medium (cyclo {CYCLO_CLEAN_MAX + 1}–{CYCLO_MEDIUM_MAX} "
        f"or cog {COGNITIVE_CLEAN_MAX + 1}–{COGNITIVE_MEDIUM_MAX})"
    )


def _high_metric() -> str:
    return f"Above High (cyclo > {CYCLO_MEDIUM_MAX} or cog > {COGNITIVE_MEDIUM_MAX})"


def _summary_rows(block: ComplexityBlock) -> list[str]:
    medium, high = _split_counts(block)
    high_mark = "Pass" if high == 0 else "Above"
    return [
        f"| Functions analysed | {block.functionsAnalysed} | complexity.enabled = true |",
        f"| {_medium_metric()} | {medium} | {_MEDIUM_NOTE} |",
        (
            f"| {_high_metric()} | {high} | "
            f"{high_mark} — rows above this enter Plan to fix |"
        ),
        (
            f"| Max cyclomatic | {block.maxCyclomatic} | "
            f"{_cutoff_rule(block.maxCyclomatic, CYCLO_MEDIUM_MAX)} |"
        ),
        (
            f"| Max cognitive | {block.maxCognitive} | "
            f"{_cutoff_rule(block.maxCognitive, COGNITIVE_MEDIUM_MAX)} |"
        ),
        (
            f"| P95 cyclomatic / cognitive | {block.p95Cyclomatic} / {block.p95Cognitive} "
            "| Informational |"
        ),
    ]


def _band_name(hotspot: ComplexityHotspot) -> str:
    severity = band_for_scores(
        cyclomatic=hotspot.cyclomatic,
        cognitive=hotspot.cognitive,
    ).severity
    if severity is None:
        return "Clean"
    return severity.value.title()


def _hotspot_lines(hotspots: list[ComplexityHotspot]) -> list[str]:
    if not hotspots:
        return []
    lines = [
        "### Top complexity hotspots",
        "",
        "| File | Function | Line | Cyclomatic | Cognitive | Band |",
        "|------|----------|-----:|----------:|----------:|------|",
    ]
    for hotspot in hotspots:
        file_cell = f"`{hotspot.file}`"
        if hotspot.importerCount is not None:
            file_cell = f"{file_cell} (imported by {hotspot.importerCount})"
        lines.append(
            f"| {file_cell} | `{hotspot.function}` | {hotspot.line} | "
            f"{hotspot.cyclomatic} | {hotspot.cognitive} | {_band_name(hotspot)} |"
        )
    lines.append("")
    return lines


def _render_complexity_section(report: FindingReport) -> list[str]:
    """Fast Brain cyclomatic + cognitive — Top-N table (LLM detail is separate)."""
    block = report.complexity
    if block is None:
        return []
    lines = [
        "## Complexity (Fast Brain)",
        "",
        "| Metric | Value | Rule / Status |",
        "|--------|------:|---------------|",
        *_summary_rows(block),
        "",
    ]
    lines.extend(_hotspot_lines(block.hotspots))
    for note in block.notes:
        lines.append(f"_{note}._")
        lines.append("")
    lines.append(_FOOTNOTE)
    lines.append("")
    return lines
