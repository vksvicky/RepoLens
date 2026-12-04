# src/repolens/testing/inventory.py
"""F1 — Count test files and test cases (Python: ast), not file-only ratios."""

from __future__ import annotations

import ast
import json
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from repolens.inventory import FileEntry
from repolens.schema import TestingInventoryBlock

_TEST_DIR_MARKERS = ("/tests/", "/test/")
_COVERAGE_CANDIDATES = (
    "coverage/coverage.xml",
    "coverage.xml",
    "coverage/coverage.json",
    "coverage.json",
    "coverage/lcov.info",
    "lcov.info",
)


def _is_python(entry: FileEntry) -> bool:
    return entry.relative.replace("\\", "/").endswith(".py")


def _looks_like_test_file(relative: str) -> bool:
    norm = relative.replace("\\", "/")
    name = Path(norm).name
    if name.startswith("test_") and name.endswith(".py"):
        return True
    if name.endswith("_test.py"):
        return True
    lower = f"/{norm.lower()}"
    return any(m in lower for m in _TEST_DIR_MARKERS)


def _is_unittest_testcase(bases: list[ast.expr]) -> bool:
    for base in bases:
        if isinstance(base, ast.Name) and base.id in {"TestCase", "IsolatedAsyncioTestCase"}:
            return True
        if isinstance(base, ast.Attribute) and base.attr in {
            "TestCase",
            "IsolatedAsyncioTestCase",
        }:
            return True
    return False


def _count_test_cases(source: str) -> int:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return 0
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test"):
                count += 1
    return count


def _is_counted_method(name: str) -> bool:
    if name.startswith("test") or name.startswith("_"):
        return False
    return not (name.startswith("__") and name.endswith("__"))


def _count_public_methods(node: ast.ClassDef) -> int:
    if _is_unittest_testcase(node.bases):
        return 0
    return sum(
        1
        for child in node.body
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
        and _is_counted_method(child.name)
    )


def _count_production_functions(source: str) -> int:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return 0
    count = 0
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("test"):
                count += 1
        elif isinstance(node, ast.ClassDef):
            count += _count_public_methods(node)
    return count


@dataclass
class TestingInventoryResult:
    block: TestingInventoryBlock = field(
        default_factory=lambda: TestingInventoryBlock()
    )


def line_coverage_percent(root: Path) -> float | None:
    """Read a line-coverage percent from a report the project already wrote."""
    for relative in _COVERAGE_CANDIDATES:
        path = root / relative
        if not path.is_file():
            continue
        percent = _percent_in_file(path)
        if percent is not None:
            return percent
    return None


def _clamp_percent(value: float) -> float | None:
    if value < 0 or value > 100:
        return None
    return round(value, 1)


def _percent_in_file(path: Path) -> float | None:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    if path.suffix == ".xml":
        return _percent_from_xml(text)
    if path.suffix == ".json":
        return _percent_from_json(text)
    return _percent_from_lcov(text)


def _percent_from_xml(text: str) -> float | None:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    raw = root.attrib.get("line-rate")
    if raw is None:
        return None
    try:
        rate = float(raw)
    except ValueError:
        return None
    if rate <= 1:
        rate *= 100
    return _clamp_percent(rate)


def _percent_from_json(text: str) -> float | None:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    totals = data.get("totals") if isinstance(data, dict) else None
    if not isinstance(totals, dict) or totals.get("percent_covered") is None:
        return None
    try:
        return _clamp_percent(float(totals["percent_covered"]))
    except (TypeError, ValueError):
        return None


def _percent_from_lcov(text: str) -> float | None:
    found = lines = 0
    for line in text.splitlines():
        try:
            if line.startswith("LH:"):
                found += int(line[3:])
            elif line.startswith("LF:"):
                lines += int(line[3:])
        except ValueError:
            return None
    if lines <= 0:
        return None
    return _clamp_percent(100.0 * found / lines)


def run_testing_inventory(
    root: Path,
    entries: Sequence[FileEntry],
    *,
    enabled: bool = True,
) -> TestingInventoryResult:
    if not enabled:
        return TestingInventoryResult()

    test_files = 0
    test_cases = 0
    prod_funcs = 0
    notes: list[str] = []

    for entry in entries:
        if not _is_python(entry):
            continue
        try:
            text = entry.path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            notes.append(f"skipped {entry.relative}: {exc}"[:200])
            continue
        if _looks_like_test_file(entry.relative):
            test_files += 1
            test_cases += _count_test_cases(text)
        else:
            prod_funcs += _count_production_functions(text)

    ratio = (
        round(test_cases / prod_funcs, 2) if prod_funcs > 0 else 0.0
    )
    block = TestingInventoryBlock(
        testFileCount=test_files,
        testCaseCount=test_cases,
        productionFunctionCount=prod_funcs,
        testsPerProductionFunction=ratio,
        lineCoveragePercent=line_coverage_percent(root),
        notes=notes,
    )
    return TestingInventoryResult(block=block)
