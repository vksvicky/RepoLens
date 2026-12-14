"""HTML folds the long reference lists and the long review-note groups."""

from __future__ import annotations

from repolens.report import render_markdown
from repolens.report_html import render_full_report_html
from repolens.schema import ChangeSetBlock, CoverageBlock, FindingReport, Issue, Severity, Summary


def test_html_sections_collapse_and_markdown_stays_open() -> None:
    report = FindingReport(confidence=40, summary=Summary())
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    html = render_full_report_html(report)
    assert "<details" not in markdown
    assert html.count("<h2 ") == html.count('<details class="section" open>')
    assert '<summary><h2 id="gate-verdict">Gate verdict</h2></summary>' in html
    assert 'href="#gate-verdict"' in html
    counted = FindingReport(
        confidence=40,
        summary=Summary(),
        issues=[
            Issue(
                severity=Severity.HIGH,
                priority="P1",
                category="sec.secrets",
                file="src/a.py",
                line=4,
                title="Token in a log line",
                explanation="The token is written to the log.",
                impact="A reader of the log can reuse the token.",
                recommendedFix="Remove the token.",
                codeExample="log(token)\n",
                source="heuristic",
            ),
            Issue(
                severity=Severity.MEDIUM,
                priority="P1",
                category="rel.edge_cases",
                file="src/b.py",
                line=8,
                title="Missing timeout on the client",
                explanation="The call can hang.",
                recommendedFix="Set a timeout.",
                source="llm",
            ),
        ],
    )
    counted_html = render_full_report_html(counted)
    assert (
        '<summary><h2 id="p1-security">Security</h2>'
        '<span class="section-count">1 confirmed · 1 review note</span></summary>'
    ) in counted_html
    assert "details.section > summary h2 { display: inline;" in counted_html
    assert "section-count { margin-left: 0.6rem; color: CanvasText;" in counted_html
    assert "p.kind-note { background: transparent; color: CanvasText;" in counted_html
    assert 'class="contents"' in html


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
    assert "<summary>Paths</summary>" not in html
    assert "src/\n└── app.py" in markdown
    tests_at = html.index("<summary>Tests</summary>")
    close_at = html.index("</details>", tests_at)
    omitted_at = html.index("Omitted 2 callers.")
    assert "test_app.py" in html[tests_at:close_at]
    assert close_at < omitted_at
    assert 'id="changed-with-callers-no-importing-tests"' in html
    assert html.index('id="changed-with-callers-no-importing-tests"') < tests_at


def _note(title: str, *, line: int) -> Issue:
    return Issue(
        severity=Severity.MEDIUM,
        priority="P3",
        category="rel.edge_cases",
        file="src/app.py",
        line=line,
        title=title,
        explanation="Branches are hard to test.",
        recommendedFix="Extract a helper",
        source="llm",
        stableId=f"fp{line}",
    )


def _confirmed() -> Issue:
    return Issue(
        severity=Severity.MEDIUM,
        priority="P3",
        category="heuristic.complexity",
        file="src/app.py",
        line=9,
        title="Measured complexity",
        explanation="The function is above the threshold.",
        recommendedFix="Split it",
        codeExample="def split():\n    return 1\n",
        source="heuristic",
        stableId="measured",
    )


def test_html_folds_review_notes_when_a_band_has_many_or_none_confirmed() -> None:
    many = FindingReport(
        confidence=40,
        summary=Summary(),
        issues=[_note(f"Note {index}", line=index) for index in range(1, 5)] + [_confirmed()],
    )
    html = render_full_report_html(many)
    markdown = render_markdown(many, mode="review", commit_go="n/a", push_go="n/a")
    summary = "Review notes (4 AI notes — do not hold the release)."
    assert "<details>" not in markdown
    assert "Why: Branches are hard to test." in markdown
    assert summary in html
    start = html.index(summary)
    close = html.index("</details>", start)
    folded = html[start:close]
    assert "Note 1" in folded
    assert "Extract a helper" in folded
    assert 'class="flow"' not in folded
    assert html.index("Measured complexity") < start

    open_notes = FindingReport(
        confidence=40,
        summary=Summary(),
        issues=[_note("One", line=1), _note("Two", line=2), _confirmed()],
    )
    open_html = render_full_report_html(open_notes)
    assert "AI notes — do not hold the release" not in open_html
    assert "<p><strong>Review notes</strong></p>" in open_html
    note_card = open_html.split("One", 1)[1].split("</article>", 1)[0]
    assert 'class="flow"' not in note_card

    only_notes = FindingReport(
        confidence=40,
        summary=Summary(),
        issues=[_note("Only", line=3)],
    )
    only_html = render_full_report_html(only_notes)
    assert "Review notes (1 AI note — do not hold the release)." in only_html
