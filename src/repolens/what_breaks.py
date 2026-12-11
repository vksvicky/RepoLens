"""Facts for a git change-set: callers, missing companions, and tests.

The lists are not findings. They do not change severity counts or exit code 1.
"""

from __future__ import annotations

import ast
import json
import logging
import re
import subprocess
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from repolens.git_churn import GitChurnError, is_safe_since
from repolens.git_refs import git_available
from repolens.graph.query import direct_dependents
from repolens.graph.types import GraphResult, GraphStatus
from repolens.inventory import IGNORE_DIR_NAMES, IGNORE_SUFFIXES, _is_ignored
from repolens.module_paths import module_to_path, path_to_module
from repolens.path_globs import DEFAULT_REVIEW_SKIP_GLOBS, is_skipped_path
from repolens.report_tree import flat_name_lines, path_tree_block

logger = logging.getLogger(__name__)

SHALLOW_HISTORY_NOTE = "Shallow or short git history; companion check skipped."
EMPTY_CHANGE_NOTE = "No files in this change-set."
NO_PYTHON_NOTE = "Callers are Python import neighbours. This change has no Python file."
NO_TEST_NOTE = "No test module imports these files."
GRAPH_SKIP_NOTE = "Callers skipped: import graph was not built."

_CALLER_CAP = 40
_COMPANION_CAP = 20
_TEST_CAP = 20
_PREVIEW = 5
_MIN_SHARED = 3
_MIN_COMMITS = 3
_MAX_COMMIT_FILES = 30
_SHA = r"[0-9a-f]{40}"

CommitFiles = tuple[str, tuple[str, ...]]


@dataclass
class WhatBreaks:
    change_set: list[str]
    callers: list[dict[str, str]] = field(default_factory=list)
    missing_companions: list[dict[str, str | int]] = field(default_factory=list)
    tests: list[dict[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    callers_without_tests: list[str] = field(default_factory=list)
    diagram_focus: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "changeSet": self.change_set,
            "callers": self.callers,
            "missingCompanions": self.missing_companions,
            "tests": self.tests,
            "notes": self.notes,
            "callersWithoutTests": self.callers_without_tests,
            "diagramFocus": self.diagram_focus,
        }


def history_argv(since: str) -> list[str]:
    return [
        "git",
        "log",
        f"--since={since}",
        "--no-merges",
        "--pretty=format:%H",
        "--name-only",
    ]


def what_breaks(
    root: Path,
    changed_paths: Sequence[str],
    *,
    since: str = "6.months",
    graph: GraphResult | None = None,
    commits: Sequence[CommitFiles] | None = None,
    history_required: bool = False,
) -> WhatBreaks:
    """Callers, companions, and importing tests for ``changed_paths``."""
    changed = [path.replace("\\", "/") for path in changed_paths]
    if not changed:
        return WhatBreaks(change_set=[], notes=[EMPTY_CHANGE_NOTE])
    if not is_safe_since(since):
        raise GitChurnError(f"unsafe since: {since!r}")
    result = WhatBreaks(change_set=list(changed))
    caller_rows = _collect_callers(result, root, graph)
    result.callers, omitted = _cap(caller_rows, _CALLER_CAP, "callers")
    if omitted:
        result.notes.append(omitted)
    _fill_companions(
        result,
        root,
        since=since,
        commits=commits,
        history_required=history_required,
    )
    test_rows = _collect_tests(result, root)
    result.tests, test_note = _cap(test_rows, _TEST_CAP, "tests")
    if test_note:
        result.notes.append(test_note)
    elif not test_rows:
        result.notes.append(NO_TEST_NOTE)
    result.callers_without_tests = _callers_without_tests(caller_rows, test_rows)
    result.diagram_focus = _diagram_focus(caller_rows, result.callers_without_tests)
    return result


def imported_names(tree: ast.AST) -> set[str]:
    """Module names an import statement can resolve to, including ``from pkg import foo``."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(
                f"{node.module}.{alias.name}"
                for alias in node.names
                if alias.name != "*"
            )
    return found


def _what_breaks_text(result: WhatBreaks) -> str:
    if not result.change_set:
        return result.notes[0] if result.notes else EMPTY_CHANGE_NOTE
    return "\n".join(brief_lines(result))


def format_what_breaks(result: WhatBreaks, *, as_json: bool) -> str:
    rendered = json.dumps(result.as_dict(), indent=2) if as_json else _what_breaks_text(result)
    return rendered


def brief_lines(result: WhatBreaks) -> list[str]:
    lines = ["What breaks"]
    if result.callers_without_tests:
        lines.append("Changed with callers, no importing tests")
        lines.extend(f"  {path}" for path in result.callers_without_tests)
    lines.extend(_preview("Callers", result.callers))
    lines.extend(_preview("Missing companions", result.missing_companions))
    lines.extend(_preview("Tests", result.tests))
    lines.extend(result.notes)
    return lines


def what_breaks_markdown(report: object) -> list[str]:
    block = getattr(report, "whatBreaks", None)
    if not block:
        return []
    lines = [
        "## What breaks",
        "",
        (
            "A caller imports a file in this change. "
            "A missing companion usually lands in the same commits and is not in this diff. "
            "A test imports a file in this change. "
            "A row in the first group has at least one importer "
            "and no test module that imports it."
        ),
        "",
    ]
    callout = [str(path) for path in block.get("callersWithoutTests") or []]
    if callout:
        lines.extend(["### Changed with callers, no importing tests", ""])
        drawn = path_tree_block(callout)
        if drawn:
            lines.extend(drawn)
        else:
            lines.extend(flat_name_lines(callout))
            lines.append("")
    lines.extend(_markdown_group("Callers", block.get("callers") or []))
    lines.extend(_markdown_group("Missing companions", block.get("missingCompanions") or []))
    lines.extend(_markdown_group("Tests", block.get("tests") or []))
    for note in block.get("notes") or []:
        lines.append(f"- {note}")
    if block.get("notes"):
        lines.append("")
    return lines


def _collect_callers(
    result: WhatBreaks, root: Path, graph: GraphResult | None
) -> list[dict[str, str]]:
    python = [path for path in result.change_set if path.endswith(".py")]
    if not python:
        result.notes.append(NO_PYTHON_NOTE)
        return []
    if graph is None or graph.status != GraphStatus.OK:
        result.notes.append(GRAPH_SKIP_NOTE)
        return []
    rows: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for changed in python:
        module = path_to_module(root, changed)
        if module is None:
            continue
        for importer in direct_dependents(graph, module):
            if importer == module:
                continue
            caller = module_to_path(root, importer)
            pair = (caller, changed)
            if caller is None or pair in seen:
                continue
            seen.add(pair)
            rows.append({"path": caller, "changed": changed})
    rows.sort(key=lambda row: (row["changed"], row["path"]))
    return rows


def _callers_without_tests(
    callers: Sequence[dict[str, str]],
    tests: Sequence[dict[str, str]],
) -> list[str]:
    tested = {row["changed"] for row in tests}
    return sorted({row["changed"] for row in callers if row["changed"] not in tested})


def _diagram_focus(callers: Sequence[dict[str, str]], callout: Sequence[str]) -> str | None:
    if callout:
        return None
    counts: dict[str, int] = defaultdict(int)
    for row in callers:
        counts[row["changed"]] += 1
    if not counts:
        return None
    return min(counts, key=lambda path: (-counts[path], path))


def _reraise_history(exc: GitChurnError, _result: WhatBreaks) -> None:
    raise exc


def _note_history(_exc: GitChurnError, result: WhatBreaks) -> None:
    result.notes.append("Companion check skipped: git history could not be read.")


def _fill_companions(
    result: WhatBreaks,
    root: Path,
    *,
    since: str,
    commits: Sequence[CommitFiles] | None,
    history_required: bool,
) -> None:
    if commits is None:
        try:
            commits = load_commit_files(root, since)
        except GitChurnError as exc:
            handler = _reraise_history if history_required else _note_history
            handler(exc, result)
            return
    if len(commits) < _MIN_COMMITS:
        result.notes.append(SHALLOW_HISTORY_NOTE)
        return
    counted = [paths for _sha, paths in commits if len(paths) <= _MAX_COMMIT_FILES]
    result.missing_companions, omitted = _cap(
        _rank_companions(result.change_set, counted, root),
        _COMPANION_CAP,
        "missing companions",
    )
    if omitted:
        result.notes.append(omitted)


def _rank_companions(
    changed: Sequence[str],
    commits: Sequence[tuple[str, ...]],
    root: Path,
) -> list[dict[str, str | int]]:
    changed_set = set(changed)
    shared: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for paths in commits:
        touched = [path for path in paths if path in changed_set]
        if not touched:
            continue
        for path in paths:
            if path in changed_set or not _inventory_keeps(root, path):
                continue
            for item in touched:
                shared[path][item] += 1
    rows: list[dict[str, str | int]] = []
    for path, counts in shared.items():
        best = max(counts.items(), key=lambda item: (item[1], item[0]))
        if best[1] < _MIN_SHARED:
            continue
        rows.append({"path": path, "sharedCommits": best[1], "with": best[0]})
    rows.sort(key=lambda row: (-int(row["sharedCommits"]), str(row["path"])))
    return rows


def _collect_tests(result: WhatBreaks, root: Path) -> list[dict[str, str]]:
    changed_modules = {
        module: path
        for path in result.change_set
        if (module := path_to_module(root, path)) is not None
    }
    rows: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for relative in _test_files(root):
        names = _names_in_test(root, relative, result.notes)
        if names is None:
            continue
        for module, changed in sorted(changed_modules.items()):
            pair = (relative, changed)
            if module in names and pair not in seen:
                seen.add(pair)
                rows.append({"path": relative, "changed": changed, "via": "import"})
    rows.sort(key=lambda row: (row["path"], row["changed"]))
    return rows


def _names_in_test(root: Path, relative: str, notes: list[str]) -> set[str] | None:
    try:
        source = (root / relative).read_text(encoding="utf-8")
        return imported_names(ast.parse(source, filename=relative))
    except SyntaxError:
        notes.append(f"Skipped {relative}: syntax error.")
        return None
    except (OSError, UnicodeDecodeError):
        notes.append(f"Skipped {relative}: unreadable.")
        return None


def _test_files(root: Path) -> list[str]:
    found: list[str] = []
    for path in root.rglob("*.py"):
        if not path.is_file():
            continue
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError:
            continue
        if _is_test_path(relative) and _inventory_keeps(root, relative):
            found.append(relative)
    return sorted(found)


def _is_test_path(relative: str) -> bool:
    parts = tuple(Path(relative).parts)
    name = parts[-1]
    return (
        "tests" in parts
        or "test" in parts
        or name.startswith("test_")
        or name.endswith("_test.py")
    )


def load_commit_files(root: Path, since: str) -> list[CommitFiles]:
    if not is_safe_since(since):
        raise GitChurnError(f"unsafe since: {since!r}")
    if not git_available(root):
        raise GitChurnError("not a git repository")
    completed = subprocess.run(
        history_argv(since),
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise GitChurnError("git log failed")
    return _parse_name_only_log(completed.stdout or "")


def _parse_name_only_log(text: str) -> list[CommitFiles]:
    commits: list[CommitFiles] = []
    current: str | None = None
    paths: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().replace("\\", "/")
        if not line:
            continue
        if re.fullmatch(_SHA, line):
            if current is not None:
                commits.append((current, tuple(paths)))
            current = line
            paths = []
            continue
        if current is not None:
            paths.append(line)
    if current is not None:
        commits.append((current, tuple(paths)))
    return commits


def _inventory_keeps(root: Path, relative: str) -> bool:
    rel = relative.replace("\\", "/").lstrip("/")
    if not rel or ".." in Path(rel).parts:
        return False
    candidate = (root / rel)
    if not candidate.is_file():
        return False
    try:
        candidate.resolve().relative_to(root.resolve())
    except ValueError:
        logger.debug("path escapes the review root", exc_info=True)
        return False
    if any(part in IGNORE_DIR_NAMES for part in Path(rel).parts):
        return False
    if _is_ignored(candidate, root):
        return False
    if candidate.suffix.lower() in IGNORE_SUFFIXES:
        return False
    return not is_skipped_path(rel, DEFAULT_REVIEW_SKIP_GLOBS)


def _fact(row: dict[str, object]) -> str:
    """One sentence that carries the same fields as the JSON row."""
    path = str(row.get("path", ""))
    changed = row.get("changed")
    other = row.get("with")
    shared = row.get("sharedCommits")
    if shared is not None and other:
        return f"`{path}` shares {shared} commits with `{other}`"
    if changed:
        return f"`{path}` imports `{changed}`"
    return f"`{path}`"


def _preview(title: str, rows: Sequence[dict[str, object]]) -> list[str]:
    lines = [title]
    for row in rows[:_PREVIEW]:
        lines.append(f"  {_fact(row).replace('`', '')}")
    extra = len(rows) - _PREVIEW
    if extra > 0:
        lines.append(f"  +{extra} more")
    return lines


def _markdown_group(title: str, rows: Sequence[dict[str, object]]) -> list[str]:
    lines = [f"### {title}", ""]
    if not rows:
        lines.extend(["_None._", ""])
        return lines
    for row in rows:
        lines.append(f"- {_fact(row)}")
    lines.append("")
    return lines


def _cap(
    rows: list[dict[str, object]],
    limit: int,
    label: str,
) -> tuple[list[dict[str, object]], str | None]:
    if len(rows) <= limit:
        return rows, None
    return rows[:limit], f"Omitted {len(rows) - limit} {label}."
