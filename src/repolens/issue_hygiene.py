"""Drop model notes that repeat a measurement or deny a measurement."""

from __future__ import annotations

import ast
import logging
from pathlib import Path

from repolens.schema import Issue

_PLACEHOLDER_FILES = frozenset({"n/a", "na", "none", "unknown", "null", "-"})

_TESTING_DENIALS = (
    "lack of comprehensive testing",
    "lacks comprehensive testing",
    "lacks tests",
    "no tests",
    "without tests",
    "untested",
    "insufficient test",
)


def _repo_file(root: Path, relative: str) -> bool:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        return False
    candidate = (root / path).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return False
    return candidate.is_file()


def drop_phantom_files(issues: list[Issue], *, root: Path) -> list[Issue]:
    """Drop a model note whose path is not a file in the repository.

    A file field of ``N/A`` is not a path, so it is kept.
    """
    kept: list[Issue] = []
    for issue in issues:
        if issue.source != "llm":
            kept.append(issue)
            continue
        relative = issue.file.replace("\\", "/").removeprefix("./").strip()
        if relative.lower() in _PLACEHOLDER_FILES:
            kept.append(issue)
            continue
        if _repo_file(root, relative):
            kept.append(issue)
    return kept


def disambiguate_repeated_titles(issues: list[Issue], *, root: Path) -> list[Issue]:
    """When several model notes share a title, name the function at that line.

    A title that is already unique, a confirmed finding, and a file that is
    not Python stay as they are.
    """
    from collections import Counter

    from repolens.issue_ids import stable_id

    counts = Counter(
        issue.title for issue in issues if issue.source == "llm" and issue.title.strip()
    )
    repeated = {title for title, count in counts.items() if count > 1}
    if not repeated:
        return list(issues)
    texts: dict[str, str] = {}
    names: dict[tuple[str, int], str] = {}
    out: list[Issue] = []
    for issue in issues:
        name = ""
        if issue.source == "llm" and issue.title in repeated:
            name = _function_name(root, issue.file, issue.line, texts, names)
        if not name or name in issue.title:
            out.append(issue)
            continue
        title = f"{issue.title} ({name})"
        update: dict[str, str] = {"title": title}
        if issue.stableId:
            update["stableId"] = stable_id(
                category=issue.category,
                file=issue.file,
                title=title,
            )
        out.append(issue.model_copy(update=update))
    return out


def _function_name(
    root: Path,
    relative: str,
    line: int,
    texts: dict[str, str],
    names: dict[tuple[str, int], str],
) -> str:
    path = relative.replace("\\", "/").removeprefix("./").strip()
    key = (path, line)
    if key in names:
        return names[key]
    if not path.endswith(".py"):
        names[key] = ""
        return ""
    if path not in texts:
        texts[path] = _read_repo_text(root, path)
    name = _innermost_function(texts[path], line)
    names[key] = name
    return name


def _read_repo_text(root: Path, relative: str) -> str:
    if not _repo_file(root, relative):
        return ""
    try:
        return (root / relative).read_text(encoding="utf-8", errors="replace")
    except OSError:
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return ""


def _innermost_function(source: str, line: int) -> str:
    if not source:
        return ""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return ""
    best_name = ""
    best_span: int | None = None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        start = node.lineno
        end = node.end_lineno or start
        if start <= line <= end:
            span = end - start
            if best_span is None or span < best_span:
                best_name = node.name
                best_span = span
    return best_name


_CHECKLIST_PREFIXES = ("sec.", "rel.", "arch.")


def _checklist_category(category: str) -> bool:
    return category.startswith(_CHECKLIST_PREFIXES)


def _proper_title_prefix(left: str, right: str) -> bool:
    shorter = left.strip().lower()
    longer = right.strip().lower()
    if not shorter or not longer or shorter == longer:
        return False
    return longer.startswith(shorter)


def _find_root(parent: dict[int, int], node: int) -> int:
    while parent[node] != node:
        parent[node] = parent[parent[node]]
        node = parent[node]
    return node


def _unite(parent: dict[int, int], left: int, right: int) -> None:
    root_left = _find_root(parent, left)
    root_right = _find_root(parent, right)
    if root_left != root_right:
        parent[root_right] = root_left


def drop_overlapping_llm_notes(issues: list[Issue]) -> list[Issue]:
    """Keep one model note when two titles on the same line repeat each other.

    A proper prefix is a shorter stripped title that starts the longer one.
    Identical titles stay, so the later rename can still tell them apart.
    A checklist category (`sec.`, `rel.`, `arch.`) wins over an invented one.
    When both or neither are checklist ids, the earlier note stays.
    """
    groups: dict[tuple[str, int], list[int]] = {}
    for index, issue in enumerate(issues):
        if issue.source != "llm":
            continue
        key = (issue.file.replace("\\", "/"), issue.line)
        groups.setdefault(key, []).append(index)

    drop: set[int] = set()
    for indexes in groups.values():
        parent = {index: index for index in indexes}
        for left_at, left in enumerate(indexes):
            for right in indexes[left_at + 1 :]:
                left_title = issues[left].title
                right_title = issues[right].title
                overlaps = _proper_title_prefix(left_title, right_title) or _proper_title_prefix(
                    right_title, left_title
                )
                if overlaps:
                    _unite(parent, left, right)

        components: dict[int, list[int]] = {}
        for index in indexes:
            components.setdefault(_find_root(parent, index), []).append(index)
        for members in components.values():
            if len(members) < 2:
                continue
            checklist = [index for index in members if _checklist_category(issues[index].category)]
            pool = checklist or members
            winner = min(pool)
            drop.update(index for index in members if index != winner)

    return [issue for index, issue in enumerate(issues) if index not in drop]


def drop_llm_echoes(issues: list[Issue]) -> list[Issue]:
    """Remove a model note that repeats a confirmed finding on the same file and line.

    The confirmed finding keeps its measured severity. The note cannot raise it.
    """
    measured = {
        (issue.file.replace("\\", "/"), issue.line)
        for issue in issues
        if issue.source != "llm"
    }
    return [
        issue
        for issue in issues
        if not (
            issue.source == "llm"
            and (issue.file.replace("\\", "/"), issue.line) in measured
        )
    ]


def denies_existing_tests(issue: Issue) -> bool:
    text = f"{issue.title} {issue.explanation}".lower()
    return any(phrase in text for phrase in _TESTING_DENIALS)


_MEGA_CLAIMS = ("mega-file", "mega file", "megafile")


def claims_unmeasured_mega_file(issue: Issue) -> bool:
    text = f"{issue.title} {issue.explanation}".lower()
    return any(phrase in text for phrase in _MEGA_CLAIMS)


def drop_unmeasured_mega_claims(
    issues: list[Issue],
    *,
    mega_file_count: int | None,
) -> list[Issue]:
    """Drop a model note that calls a file a mega-file when Fast Brain counted none."""
    if mega_file_count is None or mega_file_count > 0:
        return list(issues)
    return [
        issue
        for issue in issues
        if not (issue.source == "llm" and claims_unmeasured_mega_file(issue))
    ]


def drop_testing_denials(issues: list[Issue], *, test_case_count: int) -> list[Issue]:
    """Drop a model note that says the project has no tests when Fast Brain counted some."""
    if test_case_count <= 0:
        return list(issues)
    return [
        issue
        for issue in issues
        if not (issue.source == "llm" and denies_existing_tests(issue))
    ]
