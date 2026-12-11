"""Short name lists render as a package tree. Long lists stay flat."""

from __future__ import annotations

import json

from repolens.report import render_markdown
from repolens.report_html import render_full_report_html
from repolens.report_tree import TREE_LIMIT, path_tree
from repolens.schema import ChangeSetBlock, FindingReport, GraphBlock, Summary

_PACKS = [
    "repolens.ci_args",
    "repolens.explain_steps",
    "repolens.memory_sample",
    "repolens.provider_status",
    "repolens.heuristics.workers",
    "repolens.packs.azure_sentinel",
    "repolens.packs.fintech",
    "repolens.packs.healthtech",
    "repolens.pipeline.interrupt",
    "repolens.pipeline.run_graph",
]

_TREE = """\
repolens/
├── ci_args
├── explain_steps
├── memory_sample
├── provider_status
├── heuristics/
│   └── workers
├── packs/
│   ├── azure_sentinel
│   ├── fintech
│   └── healthtech
└── pipeline/
    ├── interrupt
    └── run_graph"""


def test_ten_modules_group_files_before_packages() -> None:
    assert path_tree(_PACKS) == _TREE
    assert path_tree(list(reversed(_PACKS))) == _TREE


def test_slash_paths_use_the_same_tree_as_dotted_names() -> None:
    paths = [name.replace(".", "/") for name in _PACKS]
    assert path_tree(paths) == _TREE


def test_eleven_names_stay_flat() -> None:
    assert path_tree([f"mod{index:02d}" for index in range(TREE_LIMIT + 1)]) is None
    assert path_tree([f"mod{index:02d}" for index in range(TREE_LIMIT)]) is not None


def test_one_file_is_a_root_and_blanks_are_dropped() -> None:
    assert path_tree(["src/app.py", "", "  "]) == "src/\n└── app.py"
    assert path_tree(["src\\app.py"]) == "src/\n└── app.py"
    assert path_tree([]) is None


def test_every_leaf_joins_back_to_an_input_name() -> None:
    drawn = path_tree(["src/repolens/report.py", "tests/test_report.py"])
    assert drawn is not None
    leaves = _leaf_paths(drawn)
    assert leaves == ["src/repolens/report.py", "tests/test_report.py"]


def test_short_unreferenced_list_is_a_tree_and_json_stays_flat() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        graph=GraphBlock(status="ok", moduleCount=10, unreferencedModules=list(_PACKS)),
    )
    markdown = render_markdown(report, mode="full", commit_go="go", push_go="go")
    html = render_full_report_html(report)
    payload = json.loads(report.model_dump_json())
    assert "```text" in markdown
    assert _TREE in markdown
    assert "- `repolens.ci_args`" not in markdown
    assert "No static in-repo import points at these modules" in markdown
    assert "<summary>Unreferenced modules" not in html
    assert _TREE.splitlines()[0] in html
    assert payload["schemaVersion"] == "1.0"
    assert payload["graph"]["unreferencedModules"] == _PACKS
    assert "├──" not in report.model_dump_json()


def test_long_change_set_stays_a_capped_list_and_folds() -> None:
    paths = [f"src/file{index:02d}.py" for index in range(12)]
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        changeSet=ChangeSetBlock(base="main", pathCount=12, paths=paths, note="git"),
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    html = render_full_report_html(report)
    assert "```text" not in markdown.split("## Change-set scope", 1)[1]
    assert "- `src/file00.py`" in markdown
    assert "- `src/file09.py`" in markdown
    assert "- `src/file10.py`" not in markdown
    assert "- (+2 more)" in markdown
    assert "<summary>Paths</summary>" in html
    assert report.changeSet is not None
    assert report.changeSet.paths == paths


def test_short_change_set_is_an_open_tree() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        changeSet=ChangeSetBlock(
            base="main",
            pathCount=2,
            paths=["src/cli.py", "src/app.py"],
            note="git",
        ),
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    html = render_full_report_html(report)
    assert "src/\n├── app.py\n└── cli.py" in markdown
    assert "<summary>Paths</summary>" not in html
    assert "<pre>" in html


def test_short_callers_without_tests_are_an_open_tree() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        whatBreaks={"callersWithoutTests": ["src/cli.py", "src/app.py"]},
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    html = render_full_report_html(report)
    section = markdown.split("### Changed with callers, no importing tests", 1)[1]
    assert "src/\n├── app.py\n└── cli.py" in section
    assert "- `src/app.py`" not in section
    assert "<summary>Changed with callers, no importing tests</summary>" not in html
    assert report.whatBreaks is not None
    assert report.whatBreaks["callersWithoutTests"] == ["src/cli.py", "src/app.py"]


def test_long_callers_without_tests_cap_and_fold_without_trimming_json() -> None:
    paths = [f"pkg/mod{index:02d}.py" for index in range(11)]
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        whatBreaks={"callersWithoutTests": paths},
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    html = render_full_report_html(report)
    section = markdown.split("### Changed with callers, no importing tests", 1)[1]
    section = section.split("\n## ", 1)[0]
    assert "```text" not in section
    assert "- `pkg/mod00.py`" in section
    assert "- `pkg/mod09.py`" in section
    assert "- `pkg/mod10.py`" not in section
    assert "- (+1 more)" in section
    start = html.index("<summary>Changed with callers, no importing tests</summary>")
    close = html.index("</details>", start)
    assert "mod00.py" in html[start:close]
    assert report.whatBreaks is not None
    assert report.whatBreaks["callersWithoutTests"] == paths


def _leaf_paths(drawn: str) -> list[str]:
    """Walk a rendered tree back to slash paths."""
    found: list[str] = []
    stack: list[str] = []
    for line in drawn.splitlines():
        if "── " not in line:
            stack = [line[:-1]] if line.endswith("/") else []
            if not line.endswith("/"):
                found.append(line)
            continue
        prefix, name = line.split("── ", 1)
        stack = stack[: len(prefix) // 4 + 1]
        if name.endswith("/"):
            stack.append(name[:-1])
            continue
        found.append("/".join([*stack, name]))
    return found
