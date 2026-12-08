"""HTML folds the long reference lists and leaves the omission lines outside."""

from __future__ import annotations

from repolens.report import render_markdown
from repolens.report_html import render_full_report_html
from repolens.schema import ChangeSetBlock, CoverageBlock, FindingReport, Summary


def test_html_folds_three_lists_and_leaves_omitted_lines_outside() -> None:
    report = FindingReport(
        confidence=40,
        summary=Summary(),
        whatBreaks={
            "callers": [{"path": "src/caller.py", "changed": "src/app.py"}],
            "missingCompanions": [],
            "tests": [{"path": "tests/test_app.py", "changed": "src/app.py"}],
            "callersWithoutTests": ["src/app.py"],
            "notes": ["Omitted 2 callers."],
        },
        coverage=CoverageBlock(na={"arch.a11y": "No frontend."}),
        changeSet=ChangeSetBlock(base="main", pathCount=1, paths=["src/app.py"]),
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    html = render_full_report_html(report)
    assert "<details>" not in markdown
    assert "Omitted 2 callers." in markdown
    assert "Detail for developers" not in html
    assert "<summary>Callers</summary>" in html
    assert "<summary>Missing companions</summary>" in html
    assert "<summary>Tests</summary>" in html
    assert "<summary>Out of scope</summary>" in html
    assert "<summary>Paths</summary>" in html
    tests_at = html.index("<summary>Tests</summary>")
    close_at = html.index("</details>", tests_at)
    omitted_at = html.index("Omitted 2 callers.")
    assert "test_app.py" in html[tests_at:close_at]
    assert close_at < omitted_at
    assert 'id="changed-with-callers-no-importing-tests"' in html
    assert html.index('id="changed-with-callers-no-importing-tests"') < tests_at
