"""Local explain docs never crash on a file that is not UTF-8."""

from __future__ import annotations

from pathlib import Path

from repolens.explain_steps import large_function_doc
from repolens.schema import Issue, Severity


def _large(file: str) -> Issue:
    return Issue(
        severity=Severity.MEDIUM,
        priority="P3",
        category="heuristic.large_function",
        file=file,
        line=1,
        title="Large function",
        explanation="",
        impact="",
        recommendedFix="split",
        codeExample="",
        source="heuristic",
    )


def test_a_binary_file_has_no_local_doc(tmp_path: Path) -> None:
    (tmp_path / ".coverage").write_bytes(b"SQLite format 3\x00" + b"\x95\x00" * 64)
    assert large_function_doc(tmp_path, _large(".coverage")) is None


def test_a_missing_file_has_no_local_doc(tmp_path: Path) -> None:
    assert large_function_doc(tmp_path, _large("gone.py")) is None
