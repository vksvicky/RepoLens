"""Callers and callees for the function that holds a confirmed issue."""

from __future__ import annotations

from repolens.graph.butterfly import butterfly_for_issue, resolve_butterfly
from repolens.graph.change_svg import butterfly_figure
from repolens.report import render_markdown
from repolens.schema import FindingReport, Issue, Summary


def _issue(**kwargs: object) -> Issue:
    payload = {
        "severity": "HIGH",
        "priority": "P1",
        "category": "sec.injection",
        "file": "src/app.py",
        "line": 5,
        "title": "Unchecked call",
        "explanation": "The call can fail.",
        "impact": "A caller can miss the failure.",
        "recommendedFix": "Check the result.",
        "codeExample": "if not callee():\n    raise RuntimeError('failed')",
        "source": "heuristic",
    }
    payload.update(kwargs)
    return Issue(**payload)  # type: ignore[arg-type]


_SOURCE = """
def outer():
    caller()

def caller():
    target()

def target():
    callee()

def callee():
    leaf()

def leaf():
    return 1

def extra_a():
    target()

def extra_b():
    target()

def extra_c():
    target()

def extra_d():
    target()
"""


_PAIR = (
    "def caller():\n"
    "    target()\n"
    "\n"
    "def target():\n"
    "    callee()\n"
    "\n"
    "def callee():\n"
    "    return 1\n"
)


def test_confirmed_p1_stores_one_caller_and_one_callee() -> None:
    issue = butterfly_for_issue(_issue(line=5), _PAIR)
    assert issue.butterfly is not None
    assert issue.butterfly.function == "target"
    assert [row.name for row in issue.butterfly.callers] == ["caller"]
    assert [row.name for row in issue.butterfly.callees] == ["callee"]
    report = FindingReport(confidence=80, summary=Summary(), issues=[issue])
    markdown = render_markdown(report, mode="full", commit_go="go", push_go="go")
    assert "**Callers:** `caller`" in markdown
    assert "**Callees:** `callee`" in markdown
    figure = butterfly_figure(issue.butterfly)
    assert "caller" in figure and "callee" in figure and "target" in figure
    assert "<script" not in figure


def test_review_note_p3_unresolved_and_empty_store_nothing() -> None:
    note = butterfly_for_issue(_issue(source="llm", line=5), _PAIR)
    low = butterfly_for_issue(_issue(priority="P3", severity="LOW", line=5), _PAIR)
    missing = butterfly_for_issue(_issue(line=1), "x = 1\n")
    alone = butterfly_for_issue(_issue(line=1), "def target():\n    return 1\n")
    assert note.butterfly is None
    assert low.butterfly is None
    assert missing.butterfly is None
    assert alone.butterfly is None


def test_fifth_caller_is_omitted_and_depth_1_fills_first() -> None:
    found = resolve_butterfly(_SOURCE, "src/app.py", 8)
    assert found is not None
    assert [row.name for row in found.callers] == ["caller", "extra_a", "extra_b", "extra_c"]
    assert [row.depth for row in found.callers] == [1, 1, 1, 1]
    assert found.callees[0].name == "callee"
    assert found.callees[0].depth == 1
    assert any(row.name == "leaf" and row.depth == 2 for row in found.callees)
    assert "getattr" not in {row.name for row in found.callees}


def test_getattr_is_not_a_callee() -> None:
    source = "def target():\n    getattr(obj, 'callee')()\n"
    assert resolve_butterfly(source, "src/app.py", 1) is None
