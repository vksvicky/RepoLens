"""Structural findings recommend a principle. They do not order a patch."""

from __future__ import annotations

from pathlib import Path

from repolens.heuristics.deep_nesting import find_deep_nesting
from repolens.heuristics.large_functions import find_large_functions
from repolens.heuristics.mega_files import mega_issues_for_text
from repolens.inventory import FileEntry
from repolens.llm.setup import SYSTEM_PROMPT


def _entry(path: Path) -> FileEntry:
    return FileEntry(path=path, relative=path.name, size=path.stat().st_size, priority_band=3)


def test_a_long_file_recommends_single_responsibility(tmp_path: Path) -> None:
    path = tmp_path / "wide.py"
    path.write_text("x = 1\n" * 500, encoding="utf-8")
    issue = mega_issues_for_text(_entry(path), path.read_text(encoding="utf-8"))[0]
    fix = issue.recommendedFix.lower()
    assert "single responsibility" in fix
    assert not fix.startswith("split")
    assert issue.fixTiming == "if time permits"


def test_deep_nesting_recommends_keeping_it_simple(tmp_path: Path) -> None:
    path = tmp_path / "nested.py"
    body = "def f():\n" + "".join(f"{'    ' * 8}x = {i}\n" for i in range(12))
    path.write_text(body, encoding="utf-8")
    issue = find_deep_nesting([_entry(path)])[0]
    fix = issue.recommendedFix.lower()
    assert "keep it simple" in fix
    assert not fix.startswith("flatten")


def test_a_long_function_recommends_single_responsibility(tmp_path: Path) -> None:
    path = tmp_path / "long.py"
    path.write_text("def work():\n" + "    x = 1\n" * 80, encoding="utf-8")
    issue = find_large_functions([_entry(path)])[0]
    fix = issue.recommendedFix.lower()
    assert "single responsibility" in fix
    assert not fix.startswith("extract")


def test_the_prompt_does_not_order_a_patch() -> None:
    text = SYSTEM_PROMPT.lower()
    assert "not an order" in text
    assert "leave it empty" in text
    assert "every issue must include a non-empty codeexample" not in text
