"""Direct callers and callees for the function that contains one line."""

from __future__ import annotations

import ast
import logging
from collections.abc import Iterable

from repolens.schema import ButterflyBlock, ButterflyCall, Issue

_LIMIT = 4
logger = logging.getLogger(__name__)


def _enclosing(tree: ast.AST, line: int) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    best: ast.FunctionDef | ast.AsyncFunctionDef | None = None
    best_span: int | None = None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        end = node.end_lineno or node.lineno
        if node.lineno <= line <= end:
            span = end - node.lineno
            if best_span is None or span < best_span:
                best = node
                best_span = span
    return best


def _direct_names(node: ast.AST) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
            found.append((child.func.id, child.lineno))
        found.extend(_direct_names(child))
    return found


def _defined(tree: ast.AST) -> dict[str, int]:
    lines: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines.setdefault(node.name, node.lineno)
    return lines


def _calls_by_function(tree: ast.AST) -> dict[str, list[tuple[str, int]]]:
    calls: dict[str, list[tuple[str, int]]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            calls.setdefault(node.name, []).extend(_direct_names(node))
    return calls


def _fill(
    names: Iterable[tuple[str, int, int]],
    *,
    file: str,
) -> list[ButterflyCall]:
    chosen: list[ButterflyCall] = []
    seen: set[str] = set()
    for name, line, depth in names:
        if name in seen:
            continue
        seen.add(name)
        chosen.append(ButterflyCall(name=name, file=file, line=line, depth=depth))
        if len(chosen) == _LIMIT:
            break
    return chosen


def _parse(source: str) -> ast.AST | None:
    try:
        return ast.parse(source)
    except SyntaxError:
        logger.debug("butterfly source did not parse", exc_info=True)
        return None


def _sorted_rows(rows: list[tuple[str, int, int]]) -> list[tuple[str, int, int]]:
    return sorted(rows, key=lambda row: (row[1], row[0]))


def _caller_rows(
    calls: dict[str, list[tuple[str, int]]],
    defined: dict[str, int],
    owner: str,
) -> list[tuple[str, int, int]]:
    depth1 = _sorted_rows(
        [
            (name, defined[name], 1)
            for name, pairs in calls.items()
            if name != owner and any(called == owner for called, _line in pairs)
        ]
    )
    known = {name for name, _line, _depth in depth1}
    depth2 = _sorted_rows(
        [
            (name, defined[name], 2)
            for name, pairs in calls.items()
            if name not in known
            and name != owner
            and any(called in known for called, _line in pairs)
        ]
    )
    return [*depth1, *depth2]


def _callee_rows(
    calls: dict[str, list[tuple[str, int]]],
    defined: dict[str, int],
    owner: str,
) -> list[tuple[str, int, int]]:
    depth1 = _sorted_rows(
        [
            (name, call_line, 1)
            for name, call_line in calls.get(owner, [])
            if name in defined and name != owner
        ]
    )
    known = {name for name, _line, _depth in depth1}
    depth2: list[tuple[str, int, int]] = []
    for callee, _line, _depth in depth1:
        for name, call_line in calls.get(callee, []):
            if name in defined and name not in known and name != owner:
                depth2.append((name, call_line, 2))
    return [*depth1, *_sorted_rows(depth2)]


def resolve_butterfly(source: str, file: str, line: int) -> ButterflyBlock | None:
    """Name the function at this line and its direct calls. Unresolved calls stay out."""
    tree = _parse(source)
    if tree is None:
        return None
    owner = _enclosing(tree, line)
    if owner is None:
        return None
    defined = _defined(tree)
    calls = _calls_by_function(tree)
    callers = _fill(_caller_rows(calls, defined, owner.name), file=file)
    callees = _fill(_callee_rows(calls, defined, owner.name), file=file)
    if not callers and not callees:
        return None
    return ButterflyBlock(function=owner.name, callers=callers, callees=callees)


def butterfly_for_issue(issue: Issue, source: str) -> Issue:
    """Store a butterfly on a confirmed P1 or P2 issue. A note or P3 stores nothing."""
    if issue.source == "llm" or issue.priority not in {"P1", "P2"}:
        return issue
    found = resolve_butterfly(source, issue.file, issue.line)
    if found is None:
        return issue
    return issue.model_copy(update={"butterfly": found})
