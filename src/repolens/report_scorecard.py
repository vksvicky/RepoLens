"""Quality scorecard table. File names are read from the findings at render time."""

from __future__ import annotations

import re

from repolens.quality import DEEP_NESTING_CATEGORY, MEGA_FILE_CATEGORY, NEAR_CLONE_CATEGORY
from repolens.schema import FindingReport, Issue, QualityScorecard

_FILE_CAP = 3
_MEGA_FILE_LINES = 500
_RELIABILITY = "#p2-bugs-reliability-performance"
_ARCHITECTURE = "#p3-architecture-quality"
_LINE_COUNT = re.compile(r"\b(\d+) lines\b")
_THRESHOLD = re.compile(r"threshold (\d+)")


def _basename(path: str) -> str:
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    return name or path


def _line_count(issue: Issue) -> int:
    match = _LINE_COUNT.search(f"{issue.title} {issue.explanation}")
    return int(match.group(1)) if match else 0


def _mega_threshold(issues: list[Issue]) -> int:
    for issue in issues:
        match = _THRESHOLD.search(issue.explanation)
        if match:
            return int(match.group(1))
    return _MEGA_FILE_LINES


def _capped_files(labels: list[str]) -> str:
    if not labels:
        return "—"
    shown = labels[:_FILE_CAP]
    extra = len(labels) - len(shown)
    body = ", ".join(shown)
    if extra:
        return f"{body} (+{extra} more)"
    return body


def _mega_labels(issues: list[Issue]) -> list[str]:
    rows: list[tuple[int, str, str]] = []
    for issue in issues:
        if issue.category != MEGA_FILE_CATEGORY or not issue.file:
            continue
        lines = _line_count(issue)
        name = _basename(issue.file)
        label = f"`{name}` ({lines})" if lines else f"`{name}`"
        rows.append((-lines, name, label))
    rows.sort()
    return [label for _lines, _name, label in rows]


def _named_files(issues: list[Issue], category: str) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for issue in issues:
        if issue.category != category or not issue.file:
            continue
        label = f"`{_basename(issue.file)}`"
        if label in seen:
            continue
        seen.add(label)
        names.append(label)
    names.sort()
    return names


def _files_cell(count: int, labels: list[str]) -> str:
    if count <= 0:
        return "—"
    return _capped_files(labels)


def _linked(label: str, href: str) -> str:
    return f"[{label}]({href})"


def _render_quality_scorecard_section(report: FindingReport) -> list[str]:
    q: QualityScorecard | None = report.quality
    if q is None:
        return []
    issues = report.issues
    mega = [issue for issue in issues if issue.category == MEGA_FILE_CATEGORY]
    threshold = _mega_threshold(mega)
    rows = [
        (
            _linked(f"Mega-files (>{threshold} lines, KISS / SRP)", _RELIABILITY),
            q.megaFileCount,
            _files_cell(q.megaFileCount, _mega_labels(issues)),
        ),
        (
            _linked("Deep nesting (KISS)", _RELIABILITY),
            q.deepNestingCount,
            _files_cell(q.deepNestingCount, _named_files(issues, DEEP_NESTING_CATEGORY)),
        ),
        (
            _linked("Near-clone clusters (DRY)", _ARCHITECTURE),
            q.nearCloneClusters,
            "—",
        ),
        ("Near-clone occurrences", q.nearCloneOccurrences, "—"),
        (
            _linked("Near-clone findings emitted", _ARCHITECTURE),
            q.nearCloneFindingsEmitted,
            _files_cell(
                q.nearCloneFindingsEmitted,
                _named_files(issues, NEAR_CLONE_CATEGORY),
            ),
        ),
        ("Files scanned", q.filesScanned, "—"),
    ]
    lines: list[str] = [
        "## Quality scorecard (Fast Brain)",
        "",
        "| Signal | Count | Files |",
        "|--------|------:|-------|",
    ]
    lines.extend(f"| {signal} | {count} | {files} |" for signal, count, files in rows)
    lines.append("")
    for note in q.notes:
        lines.append(f"_{note}._")
        lines.append("")
    lines.append("_Deterministic DRY/KISS signals — not a SOLID/DRY/KISS certification._")
    lines.append("")
    return lines
