"""Self-contained HTML for the full gate report (#163)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from repolens.cli import app
from repolens.executive_summary import render_executive_summary_html
from repolens.schema import (
    ChangeSetBlock,
    FindingReport,
    GraphBlock,
    Issue,
    ProvenanceBlock,
    Severity,
    Summary,
)

runner = CliRunner()


def _issue(priority: str, title: str) -> Issue:
    return Issue(
        severity=Severity.HIGH if priority == "P1" else Severity.MEDIUM,
        priority=priority,  # type: ignore[arg-type]
        category="demo",
        file="src/app.py",
        line=4,
        title=title,
        explanation=f"{title} needs a change",
        impact=f"{title} can fail the gate",
        recommendedFix="Change the code",
        codeExample="print(1)\n",
        source="scanner",
    )


def _report() -> FindingReport:
    return FindingReport(
        confidence=80,
        summary=Summary(high=1, medium=1),
        issues=[
            _issue("P1", "Secret in a log line"),
            _issue("P2", "Unchecked return value"),
        ],
    )


def _write_pair(tmp_path: Path) -> Path:
    report = _report()
    stem = tmp_path / "gate_review_report_review_2026-11-19_1700"
    stem.with_suffix(".json").write_text(report.model_dump_json(), encoding="utf-8")
    stem.with_suffix(".md").write_text("# Gate review\n", encoding="utf-8")
    return stem.with_suffix(".json")


def test_code_comment_stays_inside_its_finding_card() -> None:
    from repolens.report_html import _markdown_to_html

    page = _markdown_to_html(
        "\n".join(
            [
                "### [MEDIUM] First",
                "```",
                "# keep this comment in the first card",
                "value = 1",
                "```",
                "### [HIGH] Second",
                "- **Impact:** second impact",
            ]
        )
    )
    assert page.count('class="finding') == 2
    assert "sev-medium" in page
    assert "Medium, does not fail the release" in page
    assert "sev-high" in page
    assert "High, fails the release" in page
    assert "keep this comment in the first card" in page
    assert "second impact" in page


def test_full_report_html_follows_the_markdown_sections() -> None:
    from repolens.report_html import render_full_report_html
    from repolens.schema import ScannerRun

    report = _report()
    report.issues.append(
        Issue(
            severity=Severity.MEDIUM,
            priority="P1",
            category="sec.config_env",
            file=".repolens.example.toml",
            line=45,
            title="API key environment variable not validated",
            explanation="The key is read without validation",
            impact="The key can be logged",
            recommendedFix="Validate the key",
            codeExample="key = os.getenv('KEY')\n",
            source="llm",
        )
    )
    report.scannerRuns.append(ScannerRun(tool="gitleaks", status="ran", findingCount=0))
    html = render_full_report_html(report)
    card = html.split('class="finding', 1)[1].split("</article>", 1)[0]
    _assert_html_page(html)
    _assert_html_card(card, html)


def _assert_html_page(html: str) -> None:
    assert "For everyone" in html
    assert "Review note" in html
    assert "Medium, model rank, does not fail the release" in html
    assert "API key environment variable not validated" in html
    assert "Automated scanners" in html
    assert "gitleaks" in html
    assert "Gate verdict" in html
    assert 'class="finding sev-medium pri-p1 kind-note"' in html
    assert 'class="flow"' in html
    assert 'href="#p2-bugs-reliability-performance">Reliability' in html
    assert "Detail for developers" not in html
    assert 'href="#p1-security"' in html
    assert 'class="contents"' in html
    assert 'id="flow"' in html
    assert 'href="#flow">Flow' in html


def _assert_html_card(card: str, html: str) -> None:
    assert 'class="flow"' in card
    assert "<svg" in card
    assert 'class="mermaid"' not in card
    assert "flowchart TD" not in card
    assert "What is happening" in card
    assert "Why it matters" in card
    assert "One option" in card
    assert 'class="pane recommended"' in card
    assert "Change the code" in card
    assert "**Impact:**" not in html
    assert "The key can be logged" in html
    assert "<script" not in html
    assert 'href="http' not in html


def test_full_report_html_uses_the_written_markdown() -> None:
    from repolens.report_html import render_full_report_html

    markdown = (
        "# Gate review report — Demo — 2026-11-19 19:36 UTC\n\n"
        "## Gate verdict\n\n"
        "- **Gate confidence:** 95%\n\n"
        "## Model notes\n\n"
        "- **API key** (`.repolens.example.toml:45`). missing validation\n\n"
        "## Metrics\n\n"
        "| Metric | Value |\n"
        "|--------|-------|\n"
        "| Gate confidence | 95% |\n"
    )
    html = render_full_report_html(_report(), markdown=markdown)
    assert "Gate review report — Demo — 2026-11-19 19:36 UTC" in html
    assert "missing validation" in html
    assert "<table>" in html
    assert "95%" in html


def test_full_report_html_shows_two_priorities_without_network() -> None:
    from repolens.report_html import render_full_report_html

    html = render_full_report_html(_report())
    assert '<h2 id="p1-security">Security</h2>' in html
    assert '<h2 id="p2-bugs-reliability-performance">Reliability</h2>' in html
    assert "Secret in a log line" in html
    assert "Unchecked return value" in html
    assert "<style>" in html
    assert "<link" not in html
    assert "<script" not in html
    assert 'href="http' not in html
    board = render_executive_summary_html(_report())
    assert "RepoLens executive summary" in board
    assert "RepoLens gate report" not in board


def test_export_report_html_accepts_markdown_sibling(tmp_path: Path) -> None:
    json_path = _write_pair(tmp_path)
    dest = tmp_path / "out" / "gate.html"
    result = runner.invoke(
        app,
        ["export", str(json_path.with_suffix(".md")), "--report-html", str(dest)],
    )
    assert result.exit_code == 0, result.output
    assert "Report:" not in result.output
    assert "HTML report:" in result.output
    text = dest.read_text(encoding="utf-8")
    assert "Secret in a log line" in text
    assert "Unchecked return value" in text


def test_report_html_explain_uses_the_stored_fields(tmp_path: Path, monkeypatch) -> None:
    json_path = _write_pair(tmp_path)

    def _boom(_job):
        raise AssertionError("HTML explain must not call the model")

    monkeypatch.setattr("repolens.explain.run_explain", _boom)
    dest = tmp_path / "gate.html"
    result = runner.invoke(
        app,
        ["export", str(json_path), "--report-html", str(dest), "--explain"],
    )
    assert result.exit_code == 0, result.output
    text = dest.read_text(encoding="utf-8")
    assert "Explanations" in text
    assert "No model call." in text
    assert "Secret in a log line needs a change" in text
    assert "Unchecked return value needs a change" in text


def test_explain_puts_current_code_beside_the_recommendation(tmp_path: Path) -> None:
    from repolens.schema import ProvenanceBlock

    root = tmp_path / "repo"
    source = root / "src" / "app.py"
    source.parent.mkdir(parents=True)
    source.write_text("def current():\n    return 0\n", encoding="utf-8")
    outside = tmp_path / "secret.txt"
    outside.write_text("SECRET_SENTINEL\n", encoding="utf-8")
    report = _report()
    report.issues = [report.issues[0]]
    report.issues[0].file = "src/app.py"
    report.issues[0].line = 1
    report.issues[0].codeExample = "def current():\n    return 1\n"
    report.issues[0].source = "llm"
    report.provenance = ProvenanceBlock(reviewedPath=str(root))
    json_path = tmp_path / "gate_review_report_review_2026-11-19_1700.json"
    json_path.write_text(report.model_dump_json(), encoding="utf-8")
    json_path.with_suffix(".md").write_text("# Gate review\n", encoding="utf-8")
    dest = tmp_path / "gate.html"
    result = runner.invoke(
        app, ["export", str(json_path), "--report-html", str(dest), "--explain"]
    )
    assert result.exit_code == 0, result.output
    text = dest.read_text(encoding="utf-8")
    assert 'class="pane current"' in text
    assert 'class="pane recommended"' in text
    assert "return 0" in text
    assert "return 1" in text
    assert "<svg" in text
    assert "SECRET_SENTINEL" not in text
    assert "<script" not in text


def test_explain_does_not_read_outside_the_reviewed_tree(tmp_path: Path) -> None:
    from repolens.schema import ProvenanceBlock

    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("SECRET_SENTINEL\n", encoding="utf-8")
    report = _report()
    report.issues = [report.issues[0]]
    report.issues[0].file = "../secret.txt"
    report.issues[0].codeExample = "def safer():\n    return 1\n"
    report.provenance = ProvenanceBlock(reviewedPath=str(root))
    json_path = tmp_path / "gate_review_report_review_2026-11-19_1701.json"
    json_path.write_text(report.model_dump_json(), encoding="utf-8")
    json_path.with_suffix(".md").write_text("# Gate review\n", encoding="utf-8")
    dest = tmp_path / "gate.html"
    result = runner.invoke(
        app, ["export", str(json_path), "--report-html", str(dest), "--explain"]
    )
    assert result.exit_code == 0, result.output
    text = dest.read_text(encoding="utf-8")
    assert "SECRET_SENTINEL" not in text
    assert "not in the reviewed tree" in text


def test_explain_marks_a_quoted_copy_of_the_current_code(tmp_path: Path) -> None:
    from repolens.schema import ProvenanceBlock

    root = tmp_path / "repo"
    source = root / "src" / "app.py"
    source.parent.mkdir(parents=True)
    source.write_text("def current():\n    return 0\n", encoding="utf-8")
    report = _report()
    report.issues = [report.issues[0]]
    report.issues[0].file = "src/app.py"
    report.issues[0].line = 1
    report.issues[0].codeExample = "def current():\n    return 0\n"
    report.provenance = ProvenanceBlock(reviewedPath=str(root))
    json_path = tmp_path / "gate_review_report_review_2026-11-19_1702.json"
    json_path.write_text(report.model_dump_json(), encoding="utf-8")
    json_path.with_suffix(".md").write_text("# Gate review\n", encoding="utf-8")
    dest = tmp_path / "gate.html"
    result = runner.invoke(
        app, ["export", str(json_path), "--report-html", str(dest), "--explain"]
    )
    assert result.exit_code == 0, result.output
    text = dest.read_text(encoding="utf-8")
    assert "quoted this current code" in text
    assert 'class="pane recommended"' not in text


def test_an_old_graph_map_field_is_not_drawn() -> None:
    from repolens.report_html import render_full_report_html

    report = _report()
    report.graphMap = {
        "status": "ok",
        "outline": {
            "mermaid": 'flowchart LR\n  n0["app.left"]\n  n1["app.right"]\n  n0 --> n1\n',
            "edges": [{"importer": "app.left", "imported": "app.right"}],
        },
        "packages": {"groups": ["app"], "edges": [{"importer": "app", "imported": "lib"}]},
        "communities": [{"label": "app", "members": ["app.left"], "neighbors": []}],
    }
    page = render_full_report_html(report)
    assert 'id="graph-map"' not in page
    assert "app.left" not in page
    assert "<pre>flowchart" not in page


def test_recommended_pane_shows_the_fix_when_the_issue_has_no_code() -> None:
    from repolens.report_html import render_full_report_html

    report = _report()
    report.issues = [
        Issue(
            severity=Severity.MEDIUM,
            priority="P3",
            category="heuristic.mega_file",
            file="src/app.py",
            line=4,
            title="File is too long",
            explanation="The file is hard to read",
            impact="A change is easy to miss",
            recommendedFix="Split the file into smaller modules.",
            codeExample="",
            source="heuristic",
        )
    ]
    page = render_full_report_html(report)
    card = page.split('class="finding', 1)[1].split("</article>", 1)[0]
    pane = card.split('class="pane recommended"', 1)[1].split("</section>", 1)[0]
    assert "Split the file into smaller modules." in pane
    assert "no code example" not in pane


def test_html_module_dependencies_follow_the_markdown_order() -> None:
    from repolens.report import render_markdown
    from repolens.report_html import render_full_report_html

    report = FindingReport(
        confidence=70,
        summary=Summary(),
        changeSet=ChangeSetBlock(base="main", pathCount=1, paths=["src/app.py"]),
        graph=GraphBlock(status="ok", moduleCount=2, packageCount=1),
        provenance=ProvenanceBlock(reviewedPath="/work/demo"),
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    page = render_full_report_html(report)
    assert markdown.index("## Module dependencies") < markdown.index("## Change-set scope")
    assert markdown.index("## Change-set scope") < markdown.index("## Provenance")
    assert page.index('id="module-dependencies"') < page.index('id="change-set-scope"')
    assert page.index('id="change-set-scope"') < page.index('id="provenance"')
    assert page.index('id="automated-scanners"') < page.index('id="module-dependencies"')


def test_report_html_cannot_combine_with_evidence_pack(tmp_path: Path) -> None:
    json_path = _write_pair(tmp_path)
    result = runner.invoke(
        app,
        [
            "export", str(json_path),
            "--report-html", str(tmp_path / "gate.html"),
            "--evidence-pack",
        ],
    )
    assert result.exit_code == 2
    assert "cannot be combined" in result.output
    assert not (tmp_path / "gate.html").exists()


def test_band_headings_keep_the_pinned_html_ids() -> None:
    from repolens.report_html import _markdown_to_html

    html = _markdown_to_html("## Security\n\n## Reliability\n\n## Architecture\n")
    assert '<h2 id="p1-security">' in html
    assert '<h2 id="p2-bugs-reliability-performance">' in html
    assert '<h2 id="p3-architecture-quality">' in html
    assert 'id="security"' not in html
    assert 'id="reliability"' not in html
    assert 'id="architecture"' not in html
