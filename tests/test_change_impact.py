"""Change-impact diagram and the cycle cut. No grimp, scanner, or model."""

from __future__ import annotations

from pathlib import Path

from repolens.architecture.fas import review_cycle_cut
from repolens.graph.change_svg import FILL_GAP, FILL_TEST, STROKE_CHANGED, STROKE_P1
from repolens.graph.types import (
    CycleGroup,
    EdgeKind,
    GraphResult,
    GraphStatus,
    ImportEdge,
    ImportScope,
)
from repolens.schema import FindingReport, GraphBlock, Issue, Severity, Summary
from repolens.what_breaks import what_breaks, what_breaks_markdown

_VERIFY = "src/repolens/verify.py"
_CAPTION = "One candidate cut. The architecture still chooses which edge to break."


def _edge(importer: str, imported: str) -> ImportEdge:
    return ImportEdge(importer, imported, EdgeKind.RUNTIME, ImportScope.MODULE)


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _verify_tree(root: Path, *, tests: int) -> None:
    _write(root, "src/repolens/__init__.py", "")
    _write(root, _VERIFY, "x = 1\n")
    _write(root, "src/repolens/use.py", "import repolens.verify\n")
    for index in range(tests):
        _write(root, f"tests/test_{index:02d}.py", "import repolens.verify\n")


def _breaks(root: Path) -> dict[str, object]:
    result = what_breaks(
        root,
        [_VERIFY],
        graph=GraphResult(
            status=GraphStatus.OK,
            gated_edges=[_edge("repolens.use", "repolens.verify")],
        ),
        commits=(),
    )
    return result.as_dict()


def _page(block: dict[str, object], issues: list[Issue] | None = None) -> str:
    from repolens.report_html import render_full_report_html

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        issues=issues or [],
        whatBreaks=block,
    )
    return render_full_report_html(report)


def _strip(page: str) -> str:
    return page.split('class="change-impact"', 1)[1].split("</figure>", 1)[0]


def _changed_stroke(figure: str) -> str:
    rect = figure.split('class="changed"', 1)[1].split(">", 1)[0]
    return rect


def test_callout_is_stored_before_the_caps_and_drawn_in_amber(tmp_path: Path) -> None:
    _verify_tree(tmp_path, tests=0)
    block = _breaks(tmp_path)
    assert block["callersWithoutTests"] == [_VERIFY]
    assert block["diagramFocus"] is None
    text = "\n".join(what_breaks_markdown(FindingReport(
        confidence=80, summary=Summary(), whatBreaks=block,
    )))
    assert text.index("Changed with callers, no importing tests") < text.index("### Callers")
    figure = _strip(_page(block))
    assert "use.py" in figure
    assert ">imports<" in figure
    assert ">0 tests<" in figure
    assert FILL_GAP in figure
    assert FILL_TEST not in figure
    assert 'data-from="changed" data-to="caller"' not in figure


def test_a_test_import_clears_the_callout_and_draws_a_green_test(tmp_path: Path) -> None:
    _verify_tree(tmp_path, tests=1)
    block = _breaks(tmp_path)
    assert block["callersWithoutTests"] == []
    assert block["diagramFocus"] == _VERIFY
    figure = _strip(_page(block))
    assert "test_00.py" in figure
    assert ">tests<" in figure
    assert FILL_TEST in figure
    assert ">0 tests<" not in figure


def test_twenty_one_tests_stay_out_of_the_callout_after_the_cap(tmp_path: Path) -> None:
    _verify_tree(tmp_path, tests=21)
    block = _breaks(tmp_path)
    assert _VERIFY not in block["callersWithoutTests"]
    assert len(block["tests"]) == 20
    page = _page(block)
    assert "Changed with callers, no importing tests" not in page
    assert ">0 tests<" not in page


def test_export_falls_back_to_the_capped_caller_count_and_honors_diagram_focus() -> None:
    capped = {
        "changeSet": ["src/verify.py", "src/other.py"],
        "callers": [
            {"path": "src/c1.py", "changed": "src/verify.py"},
            {"path": "src/c2.py", "changed": "src/verify.py"},
            {"path": "src/c3.py", "changed": "src/other.py"},
        ],
        "missingCompanions": [],
        "tests": [],
        "notes": [],
    }
    fallback = _strip(_page(capped))
    assert "<title>src/verify.py</title>" in fallback
    assert "<title>src/other.py</title>" not in fallback
    focused = dict(capped)
    focused["callersWithoutTests"] = []
    focused["diagramFocus"] = "src/app.py"
    focused["callers"].append({"path": "src/c4.py", "changed": "src/app.py"})
    figure = _strip(_page(focused))
    assert "<title>src/app.py</title>" in figure
    assert "<title>src/other.py</title>" not in figure


def test_an_empty_stored_callout_without_a_focus_uses_the_capped_count() -> None:
    block = {
        "callersWithoutTests": [],
        "callers": [
            {"path": "src/c1.py", "changed": "src/verify.py"},
            {"path": "src/c2.py", "changed": "src/verify.py"},
            {"path": "src/c3.py", "changed": "src/other.py"},
        ],
        "missingCompanions": [],
        "tests": [],
        "notes": [],
    }
    figure = _strip(_page(block))
    assert "<title>src/verify.py</title>" in figure
    assert "<title>src/other.py</title>" not in figure


def test_p1_border_is_red_and_p3_leaves_the_box_alone() -> None:
    block = {
        "changeSet": [_VERIFY],
        "callersWithoutTests": [_VERIFY],
        "diagramFocus": None,
        "callers": [{"path": "src/repolens/use.py", "changed": _VERIFY}],
        "missingCompanions": [],
        "tests": [],
        "notes": [],
    }
    red = Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="demo",
        file=_VERIFY,
        line=1,
        title="Secret",
        explanation="A secret is in the file",
        impact="The secret can leak",
        recommendedFix="Remove it",
        codeExample="x = 1\n",
    )
    note = Issue(
        severity=Severity.LOW,
        priority="P3",
        category="demo",
        file=_VERIFY,
        line=1,
        title="Long file",
        explanation="The file is long",
        recommendedFix="Consider a split",
    )
    assert STROKE_P1 in _changed_stroke(_strip(_page(block, [red])))
    plain = _changed_stroke(_strip(_page(block, [note])))
    assert STROKE_CHANGED in plain
    assert STROKE_P1 not in plain


def test_four_callout_files_draw_three_strips() -> None:
    paths = [f"src/{name}.py" for name in ("a", "b", "c", "d")]
    block = {
        "changeSet": paths,
        "callersWithoutTests": paths,
        "diagramFocus": None,
        "callers": [
            {"path": f"src/use_{name}.py", "changed": f"src/{name}.py"}
            for name in ("a", "b", "c", "d")
        ],
        "missingCompanions": [],
        "tests": [],
        "notes": [],
    }
    page = _page(block)
    assert page.count('class="change-impact"') == 3
    assert "<title>src/d.py</title>" not in page


def test_a_companion_arrow_leaves_the_changed_file() -> None:
    block = {
        "changeSet": [_VERIFY],
        "callersWithoutTests": [_VERIFY],
        "diagramFocus": None,
        "callers": [{"path": "src/repolens/use.py", "changed": _VERIFY}],
        "missingCompanions": [
            {"path": "docs/architecture.md", "sharedCommits": 4, "with": _VERIFY}
        ],
        "tests": [],
        "notes": [],
    }
    figure = _strip(_page(block))
    assert "co-change" in figure
    assert ">4<" in figure or "co-change 4" in figure
    assert 'data-from="changed" data-to="companion"' in figure
    assert "stroke-dasharray" in figure


def _k3() -> GraphResult:
    names = ("aa", "bb", "cc")
    edges = [_edge(src, dst) for src in names for dst in names if src != dst]
    return GraphResult(
        status=GraphStatus.OK,
        gated_edges=edges,
        cycles=[CycleGroup(modules=names)],
    )


def _eleven() -> GraphResult:
    edges: list[ImportEdge] = []
    members: list[str] = []
    for index in range(4):
        left, right = f"p{index}a", f"p{index}b"
        edges.extend([_edge(left, right), _edge(right, left)])
        members.extend([left, right])
    names = ("aa", "bb", "cc")
    edges.extend(_edge(src, dst) for src in names for dst in names if src != dst)
    members.extend(names)
    return GraphResult(
        status=GraphStatus.OK,
        gated_edges=edges,
        cycles=[CycleGroup(modules=tuple(sorted(set(members))))],
    )


def test_cycle_cut_is_null_without_full_and_html_draws_nothing() -> None:
    from repolens.report_html import render_full_report_html

    assert review_cycle_cut(_k3(), ["review"]) is None
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        graph=GraphBlock(status="ok", cycleCount=2, cyclicity=2),
    )
    page = render_full_report_html(report)
    assert report.cycleCut is None
    assert 'class="cycle-cut"' not in page


def test_full_review_stores_a_three_module_cut_and_html_draws_it() -> None:
    from repolens.report_html import render_full_report_html

    cut = review_cycle_cut(_k3(), ["review", "--full"])
    assert cut is not None
    named = {end for edge in cut["edges"] for end in (edge["importer"], edge["imported"])}
    assert named == {"aa", "bb", "cc"}
    report = FindingReport(
        confidence=80,
        summary=Summary(high=1),
        graph=GraphBlock(status="ok", cycleCount=1, cyclicity=1),
        cycleCut=cut,
    )
    page = render_full_report_html(report)
    figure = page.split('class="cycle-cut"', 1)[1].split("</figure>", 1)[0]
    assert _CAPTION in figure
    assert "aa" in figure and "bb" in figure and "cc" in figure
    assert report.summary.high == 1
    assert report.schemaVersion == "1.0"


def test_an_eleven_module_cut_is_not_stored() -> None:
    assert review_cycle_cut(_eleven(), ["review", "--full"]) is None
