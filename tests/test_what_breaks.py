"""What breaks: callers, missing companions, and tests that import the change."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from repolens.graph.types import EdgeKind, GraphResult, GraphStatus, ImportEdge, ImportScope
from repolens.schema import FindingReport, Summary
from repolens.what_breaks import (
    SHALLOW_HISTORY_NOTE,
    imported_names,
    what_breaks,
    what_breaks_markdown,
)

runner = CliRunner()


def _edge(importer: str, imported: str) -> ImportEdge:
    return ImportEdge(
        importer=importer,
        imported=imported,
        kind=EdgeKind.RUNTIME,
        scope=ImportScope.MODULE,
    )


def _graph(*edges: ImportEdge) -> GraphResult:
    return GraphResult(status=GraphStatus.OK, gated_edges=list(edges))


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_src_layout_caller_uses_package_module_not_src_prefix(tmp_path: Path) -> None:
    _write(tmp_path, "src/pkg/__init__.py", "")
    _write(tmp_path, "src/pkg/foo.py", "x = 1\n")
    _write(tmp_path, "src/pkg/bar.py", "import pkg.foo\n")
    result = what_breaks(
        tmp_path,
        ["src/pkg/foo.py"],
        graph=_graph(_edge("pkg.bar", "pkg.foo")),
        commits=(),
    )
    assert result.callers == [{"path": "src/pkg/bar.py", "changed": "src/pkg/foo.py"}]
    assert all(row["path"] != "src/pkg/foo.py" for row in result.callers)


def test_flat_layout_caller_and_callees_stay_out(tmp_path: Path) -> None:
    _write(tmp_path, "pkg/__init__.py", "")
    _write(tmp_path, "pkg/a.py", "import pkg.b\n")
    _write(tmp_path, "pkg/b.py", "x = 1\n")
    result = what_breaks(
        tmp_path,
        ["pkg/b.py"],
        graph=_graph(_edge("pkg.a", "pkg.b")),
        commits=(),
    )
    assert result.callers == [{"path": "pkg/a.py", "changed": "pkg/b.py"}]


def test_from_pkg_import_foo_is_a_test(tmp_path: Path) -> None:
    _write(tmp_path, "pkg/__init__.py", "")
    _write(tmp_path, "pkg/foo.py", "x = 1\n")
    _write(tmp_path, "tests/test_foo.py", "from pkg import foo\n")
    _write(tmp_path, "tests/test_string.py", "x = 'pkg.foo'\n# import pkg.foo\n")
    result = what_breaks(tmp_path, ["pkg/foo.py"], graph=_graph(), commits=())
    assert result.tests == [
        {"path": "tests/test_foo.py", "changed": "pkg/foo.py", "via": "import"}
    ]


def test_history_argv_marks_each_commit_with_its_hash() -> None:
    from repolens.what_breaks import history_argv

    assert history_argv("6.months") == [
        "git",
        "log",
        "--since=6.months",
        "--no-merges",
        "--pretty=format:%H",
        "--name-only",
    ]


def test_star_import_is_not_a_submodule_match() -> None:
    tree = ast.parse("from pkg import *\n")
    assert "pkg.foo" not in imported_names(tree)
    assert "pkg" in imported_names(tree)


def test_three_small_commits_name_a_companion_and_a_bulk_commit_does_not(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "src/a.py", "a = 1\n")
    _write(tmp_path, "src/c.py", "c = 1\n")
    small = ("src/a.py", "src/c.py")
    bulk = tuple(f"src/f{i}.py" for i in range(31))
    result = what_breaks(
        tmp_path,
        ["src/a.py"],
        graph=_graph(),
        commits=(
            ("1", small),
            ("2", small),
            ("3", small),
            ("4", bulk),
        ),
    )
    assert result.missing_companions == [
        {"path": "src/c.py", "sharedCommits": 3, "with": "src/a.py"}
    ]
    assert SHALLOW_HISTORY_NOTE not in result.notes


def test_one_shared_commit_is_not_a_companion(tmp_path: Path) -> None:
    _write(tmp_path, "src/a.py", "a = 1\n")
    _write(tmp_path, "src/c.py", "c = 1\n")
    result = what_breaks(
        tmp_path,
        ["src/a.py"],
        graph=_graph(),
        commits=(
            ("1", ("src/a.py", "src/c.py")),
            ("2", ("src/a.py",)),
            ("3", ("src/a.py",)),
        ),
    )
    assert result.missing_companions == []


def test_short_history_skips_companions(tmp_path: Path) -> None:
    result = what_breaks(
        tmp_path,
        ["src/a.py"],
        graph=_graph(),
        commits=(("1", ("src/a.py", "src/c.py")),),
    )
    assert result.missing_companions == []
    assert SHALLOW_HISTORY_NOTE in result.notes


def test_markdown_change_set_includes_the_path_and_absent_omits_the_heading() -> None:
    present = FindingReport(
        confidence=90,
        summary=Summary(),
        whatBreaks={
            "changeSet": ["src/a.py"],
            "callers": [{"path": "src/b.py", "changed": "src/a.py"}],
            "missingCompanions": [
                {"path": "src/c.py", "sharedCommits": 4, "with": "src/a.py"}
            ],
            "tests": [{"path": "tests/test_a.py", "changed": "src/a.py", "via": "import"}],
            "notes": [],
        },
    )
    text = "\n".join(what_breaks_markdown(present))
    assert "## What breaks" in text
    assert "`src/b.py` imports `src/a.py`" in text
    assert "`src/c.py` shares 4 commits with `src/a.py`" in text
    assert "`tests/test_a.py` imports `src/a.py`" in text
    absent = FindingReport(confidence=90, summary=Summary())
    assert what_breaks_markdown(absent) == []
    assert absent.whatBreaks is None


def test_empty_change_set_json_is_valid() -> None:
    from repolens.what_breaks import format_what_breaks

    result = what_breaks(Path("."), [], commits=(), graph=_graph())
    raw = format_what_breaks(result, as_json=True)
    payload = json.loads(raw)
    assert payload["changeSet"] == []
    assert payload["callers"] == []
    assert payload["missingCompanions"] == []
    assert payload["tests"] == []
    assert payload["notes"]


def test_breaks_command_rejects_bad_format_and_missing_git(tmp_path: Path) -> None:
    from repolens.cli.app import app

    bad = runner.invoke(app, ["breaks", "--path", str(tmp_path), "--format", "xml"])
    assert bad.exit_code == 2
    missing = runner.invoke(app, ["breaks", "--path", str(tmp_path), "--since", "not a window"])
    assert missing.exit_code == 2
    not_git = runner.invoke(app, ["breaks", "--path", str(tmp_path)])
    assert not_git.exit_code == 3


@pytest.mark.parametrize("forbidden", ["run_scanners", "chat_completion"])
def test_command_module_does_not_name_scanners_or_the_model(forbidden: str) -> None:
    source = Path("src/repolens/cli/commands_breaks.py").read_text(encoding="utf-8")
    assert forbidden not in source
