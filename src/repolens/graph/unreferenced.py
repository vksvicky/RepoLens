"""Modules nothing imports, and modules a removed import did not orphan."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from repolens.graph.types import GraphResult

_REMOVED_IMPORT = re.compile(
    r"^(?:import\s+([A-Za-z_][\w.]*)|from\s+([A-Za-z_][\w.]*)\s+import\b)"
)


def _parts(name: str) -> list[str]:
    return [part for part in name.split(".") if part]


def _is_test_or_main(name: str) -> bool:
    parts = _parts(name)
    if not parts:
        return False
    if parts[-1] in {"__main__", "conftest"} or parts[-1].startswith("test_"):
        return True
    return "tests" in parts or "test" in parts


def unreferenced_modules(
    graph: GraphResult,
    *,
    entry_points: Sequence[str] = (),
) -> list[str]:
    """Modules in the current graph that no edge touches.

    A module that imports another module is a root of this tree, not an orphan.
    Test modules, ``__main__``, and declared entry points stay off the list.
    The result is not a finding.
    """
    imported = {edge.imported for edge in graph.gated_edges}
    importers = {edge.importer for edge in graph.gated_edges}
    declared = set(entry_points)
    names = graph.module_names or tuple(sorted(importers | imported))
    return sorted(
        name
        for name in names
        if name not in imported
        and name not in importers
        and name not in declared
        and not _is_test_or_main(name)
    )


def _file_stems(file: str) -> set[str]:
    path = PurePosixPath(file.replace("\\", "/"))
    stems = {path.stem}
    if path.stem == "__init__" and path.parent.name:
        stems.add(path.parent.name)
    return stems


def still_imported_after_change(
    graph: GraphResult,
    removed_imports: Sequence[tuple[str, str]],
) -> list[tuple[str, list[str]]]:
    """Modules a changed file stopped importing that some other module still imports.

    ``removed_imports`` is ``(file, module)`` pairs from the git diff, or from a
    base-ref graph compared with ``graph``. The current graph has no memory of
    the removed import by itself.
    """
    dropped: dict[str, set[str]] = {}
    for file, module in removed_imports:
        dropped.setdefault(module, set()).update(_file_stems(file))
    rows: list[tuple[str, list[str]]] = []
    for module in sorted(dropped):
        stems = dropped[module]
        importers = sorted(
            {
                edge.importer
                for edge in graph.gated_edges
                if edge.imported == module
                and edge.importer != module
                and not (_parts(edge.importer) and _parts(edge.importer)[-1] in stems)
            }
        )
        if importers:
            rows.append((module, importers))
    return rows


def removed_imports_from_diff(diff: str) -> list[tuple[str, str]]:
    """``(file, module)`` pairs for import lines deleted in a unified diff."""
    file = ""
    pairs: list[tuple[str, str]] = []
    for line in diff.splitlines():
        if line.startswith("diff --git ") and " b/" in line:
            file = line.split(" b/", 1)[1].strip()
            continue
        if not line.startswith("-") or line.startswith("---"):
            continue
        match = _REMOVED_IMPORT.match(line[1:].strip())
        if match is None or not file:
            continue
        module = match.group(1) or match.group(2) or ""
        if module:
            pairs.append((file, module))
    return pairs


def declared_entry_points(root: Path) -> list[str]:
    """Modules named by ``[project.scripts]`` in pyproject.toml."""
    path = root / "pyproject.toml"
    if not path.is_file():
        return []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return []
    scripts = (data.get("project") or {}).get("scripts") or {}
    if not isinstance(scripts, dict):
        return []
    modules = []
    for target in scripts.values():
        module = str(target).split(":", 1)[0].strip()
        if module:
            modules.append(module)
    return sorted(set(modules))
