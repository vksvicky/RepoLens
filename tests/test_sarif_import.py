# tests/test_sarif_import.py
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from repolens.config import ModelConfig, RepoLensConfig, ScannersConfig
from repolens.pipeline import ReviewRun, run_review
from repolens.sarif_import import (
    MAX_CODE_FLOW_STEPS,
    SarifImportError,
    SarifImportResult,
    load_many_sarif,
    load_sarif_issues,
    scanner_runs_from_imports,
)
from repolens.schema import CodeFlowStep, FindingReport, Issue, ScannerRun, Severity, Summary

FIXTURES = Path(__file__).parent / "fixtures" / "sarif"


def _location(uri: str, *, line: int = 1, uri_base: str | None = None) -> dict:
    artifact: dict = {"uri": uri}
    if uri_base is not None:
        artifact["uriBaseId"] = uri_base
    return {
        "physicalLocation": {
            "artifactLocation": artifact,
            "region": {"startLine": line},
        }
    }


def _finding(
    *,
    message: str,
    uri: str,
    level: str = "error",
    rule_id: str | None = None,
    rule: dict | None = None,
    line: int = 1,
    uri_base: str | None = None,
) -> dict:
    row: dict = {
        "level": level,
        "message": {"text": message},
        "locations": [_location(uri, line=line, uri_base=uri_base)],
    }
    if rule_id is not None:
        row["ruleId"] = rule_id
    if rule is not None:
        row["rule"] = rule
    return row


def _run(driver: str, *results: dict) -> dict:
    return {"tool": {"driver": {"name": driver}}, "results": list(results)}


def _sarif(*runs: dict) -> dict:
    return {"version": "2.1.0", "runs": list(runs)}


def test_import_eslint_relative_path(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.js").write_text("x\ny\neval(user)\n", encoding="utf-8")
    results = load_sarif_issues(FIXTURES / "minimal_eslint.sarif.json", root=tmp_path)
    assert len(results) == 1
    result = results[0]
    assert result.tool_name == "ESLint"
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue.file == "src/app.js"
    assert issue.line == 3
    assert issue.source == "scanner"
    assert issue.severity == Severity.HIGH
    assert "sarif" in (issue.category or "").lower() or any(
        "sarif" in s.lower() for s in issue.evidenceSources
    )
    assert issue.impact.strip()
    assert issue.codeExample.strip()


def test_import_skips_path_outside_root(tmp_path: Path) -> None:
    payload = _sarif(
        _run("X", _finding(rule_id="r", message="x", uri="../escape.py"))
    )
    path = tmp_path / "bad.sarif.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    results = load_sarif_issues(path, root=tmp_path)
    assert results[0].issues == []
    assert results[0].skipped >= 1


def test_import_tolerates_missing_snippet(tmp_path: Path) -> None:
    (tmp_path / "A.java").write_text("class A {}\n", encoding="utf-8")
    results = load_sarif_issues(FIXTURES / "minimal_sonar.sarif.json", root=tmp_path)
    assert len(results[0].issues) >= 1
    assert results[0].issues[0].line >= 1


def test_rule_id_falls_back_to_nested_rule_id(tmp_path: Path) -> None:
    """CodeQL/Sonar sometimes omit result.ruleId and nest under result.rule.id."""
    (tmp_path / "x.py").write_text("pass\n", encoding="utf-8")
    payload = _sarif(
        _run(
            "CodeQL",
            _finding(
                rule={"id": "py/sql-injection"},
                message="SQL injection",
                uri="x.py",
            ),
        )
    )
    path = tmp_path / "nested.sarif.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    issue = load_sarif_issues(path, root=tmp_path)[0].issues[0]
    assert "py/sql-injection" in issue.title


def test_srcroot_uri_prefix_normalises(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x=1\n", encoding="utf-8")
    payload = _sarif(
        _run(
            "CodeQL",
            _finding(
                rule_id="r",
                level="warning",
                message="m",
                uri="%SRCROOT%/src/a.py",
                uri_base="%SRCROOT%",
            ),
        )
    )
    path = tmp_path / "srcroot.sarif.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    issue = load_sarif_issues(path, root=tmp_path)[0].issues[0]
    assert issue.file == "src/a.py"


def _import_fixture(tmp_path: Path, name: str, filename: str) -> SarifImportResult:
    raw = (FIXTURES / name).read_text(encoding="utf-8")
    root_uri = tmp_path.resolve().as_uri()
    sarif_path = tmp_path / filename
    sarif_path.write_text(raw.replace("file:///ABS/ROOT", root_uri), encoding="utf-8")
    return load_sarif_issues(sarif_path, root=tmp_path)[0]


def test_import_ast_grep_fixture(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("eval(x)\n", encoding="utf-8")
    result = _import_fixture(tmp_path, "minimal_ast_grep.sarif.json", "ast-grep.sarif.json")
    assert result.tool_name == "ast-grep"
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue.file == "src/app.py"
    assert issue.line == 1
    assert issue.severity == Severity.HIGH
    assert "no-eval" in issue.title


def test_import_kics_fixture_keeps_high_and_drops_outside_path(tmp_path: Path) -> None:
    (tmp_path / "terraform").mkdir()
    (tmp_path / "terraform" / "main.tf").write_text(
        'resource "aws_s3_bucket" "b" {}\n', encoding="utf-8"
    )
    result = _import_fixture(tmp_path, "minimal_kics.sarif.json", "kics.sarif.json")
    assert result.tool_name == "KICS"
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue.file == "terraform/main.tf"
    assert issue.severity == Severity.HIGH
    assert "s3-bucket-public" in issue.title
    assert result.skipped >= 1


def test_ci_docs_import_ast_grep_and_kics() -> None:
    text = (Path(__file__).resolve().parents[1] / "docs" / "ci.md").read_text(encoding="utf-8")
    assert "ast-grep scan --format sarif" in text
    assert "kics scan -p" in text
    assert "--report-formats sarif" in text
    assert 'import-sarif "$TARGET/reports/ast-grep.sarif.json"' in text
    assert 'import-sarif "$TARGET/reports/results.sarif"' in text


def test_import_codeql_absolute_file_uri(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "leak.py").write_text("print('secret')\n", encoding="utf-8")
    raw = (FIXTURES / "minimal_codeql.sarif.json").read_text(encoding="utf-8")
    root_uri = tmp_path.resolve().as_uri()
    sarif_path = tmp_path / "codeql.sarif.json"
    sarif_path.write_text(raw.replace("file:///ABS/ROOT", root_uri), encoding="utf-8")
    results = load_sarif_issues(sarif_path, root=tmp_path)
    assert results[0].tool_name == "CodeQL"
    assert len(results[0].issues) == 1
    issue = results[0].issues[0]
    assert issue.file == "src/leak.py"
    assert issue.line == 12
    assert "py/clear-text-logging" in issue.title


def test_multi_run_keeps_per_tool_names(tmp_path: Path) -> None:
    (tmp_path / "a.js").write_text("1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("1\n", encoding="utf-8")
    payload = _sarif(
        _run(
            "ESLint",
            _finding(rule_id="e1", level="warning", message="e", uri="a.js"),
        ),
        _run(
            "CodeQL",
            _finding(rule_id="c1", level="warning", message="c", uri="b.py"),
        ),
    )
    path = tmp_path / "multi.sarif.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    results = load_sarif_issues(path, root=tmp_path)
    assert [r.tool_name for r in results] == ["ESLint", "CodeQL"]
    assert results[0].issues[0].title.startswith("ESLint:")
    assert results[1].issues[0].title.startswith("CodeQL:")


def test_scanner_runs_from_imports_success() -> None:
    issue = Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="sarif.ESLint",
        file="a.js",
        line=1,
        title="ESLint: e1",
        explanation="e",
        impact="x",
        recommendedFix="fix",
        codeExample="# x",
        fixTiming="before launch",
        source="scanner",
    )
    runs = scanner_runs_from_imports(
        [SarifImportResult(tool_name="ESLint", issues=[issue], skipped=0)]
    )
    assert len(runs) == 1
    assert runs[0].tool == "sarif:ESLint"
    assert runs[0].status == "ran"
    assert runs[0].findingCount == 1


def test_scanner_runs_from_imports_failed_parse() -> None:
    runs = scanner_runs_from_imports(
        [SarifImportResult(tool_name="sarif", issues=[], skipped=0, detail="no runs")]
    )
    assert runs[0].status == "failed"
    assert runs[0].detail == "no runs"


def test_scanner_runs_from_imports_skipped_only() -> None:
    runs = scanner_runs_from_imports(
        [SarifImportResult(tool_name="X", issues=[], skipped=2)]
    )
    assert runs[0].status == "ran"
    assert runs[0].detail == "skipped 2"


def test_require_sarif_import_missing_path_raises(tmp_path: Path) -> None:
    missing = tmp_path / "nope.sarif"
    with pytest.raises(SarifImportError, match="missing"):
        load_many_sarif([missing], root=tmp_path, require=True)


def test_require_sarif_import_unreadable_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.sarif"
    bad.write_text("{not-json", encoding="utf-8")
    with pytest.raises(SarifImportError, match="unreadable"):
        load_many_sarif([bad], root=tmp_path, require=True)


def test_soft_fail_missing_path_without_require(tmp_path: Path) -> None:
    missing = tmp_path / "nope.sarif"
    results = load_many_sarif([missing], root=tmp_path, require=False)
    assert len(results) == 1
    assert results[0].issues == []
    assert results[0].detail


def test_run_review_require_sarif_import_propagates(tmp_path: Path) -> None:
    cfg = RepoLensConfig(
        model=ModelConfig(provider=None),
        scanners=ScannersConfig(enabled=[]),
    )
    with (
        patch("repolens.pipeline.run_collect.run_scanners", return_value=([], [], [])),
        pytest.raises(SarifImportError, match="missing"),
    ):
        run_review(ReviewRun(
            path=tmp_path,
            mode="sentinel",
            config=cfg,
            out_dir=tmp_path / "r",
            scanners_only=True,
            scanners="off",
            import_sarif=[tmp_path / "missing.sarif"],
            require_sarif_import=True,
        ))


def test_run_review_merges_import_sarif(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.js").write_text("x\ny\neval(user)\n", encoding="utf-8")
    sarif_path = FIXTURES / "minimal_eslint.sarif.json"
    cfg = RepoLensConfig(
        model=ModelConfig(provider=None),
        scanners=ScannersConfig(enabled=[]),
    )
    with patch(
        "repolens.pipeline.run_collect.run_scanners",
        return_value=([], [], []),
    ):
        result = run_review(ReviewRun(
            path=tmp_path,
            mode="sentinel",
            config=cfg,
            out_dir=tmp_path / "r",
            scanners_only=True,
            scanners="off",
            import_sarif=[sarif_path],
        ))
    tools = [r.tool for r in result.report.scannerRuns]
    assert "sarif:ESLint" in tools
    assert any(i.title.startswith("ESLint:") for i in result.report.issues)


def test_fallback_scanner_refresh_keeps_import_sarif_once(tmp_path: Path) -> None:
    """Fallback re-runs scanners and re-imports SARIF; issues must not drop or duplicate."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.js").write_text("x\ny\neval(user)\n", encoding="utf-8")
    sarif_path = FIXTURES / "minimal_eslint.sarif.json"
    cfg = RepoLensConfig(
        model=ModelConfig(provider=None, fallback=True),
        scanners=ScannersConfig(enabled=["semgrep"]),
    )
    mock_run = ScannerRun(tool="semgrep", status="ran", findingCount=0)

    def fake_run_scanners(root: Path, tools: list[str], **_kwargs):
        return ([mock_run], [], [])

    with (
        patch("repolens.llm.setup.detect_ollama", return_value=False),
        patch(
            "repolens.pipeline.run_route.run_scanners",
            side_effect=fake_run_scanners,
        ) as run_scanners_mock,
    ):
        result = run_review(ReviewRun(
            path=tmp_path,
            mode="sentinel",
            config=cfg,
            out_dir=tmp_path / "r",
            scanners="off",
            import_sarif=[sarif_path],
        ))

    assert run_scanners_mock.call_count >= 1
    eslint_issues = [i for i in result.report.issues if i.title.startswith("ESLint:")]
    assert len(eslint_issues) == 1
    assert "sarif:ESLint" in [r.tool for r in result.report.scannerRuns]
    assert not any("no scanners selected" in g.lower() for g in result.report.durabilityGaps)


def _thread_step(uri: str, line: int, message: str = "") -> dict:
    location = _location(uri, line=line)
    if message:
        location["message"] = {"text": message}
    return {"location": location}


def _with_flow(finding: dict, steps: list[dict], *, extra_flows: list | None = None) -> dict:
    flows: list[dict] = [{"threadFlows": [{"locations": steps}]}]
    if extra_flows:
        flows.extend(extra_flows)
    row = dict(finding)
    row["codeFlows"] = flows
    return row


def _write_import(tmp_path: Path, payload: dict) -> list:
    path = tmp_path / "flow.sarif.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return load_sarif_issues(path, root=tmp_path)


def test_code_flow_keeps_steps_inside_the_repo(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    finding = _with_flow(
        _finding(rule_id="null-deref", level="error", message="null", uri="src/a.c", line=40),
        [
            _thread_step("src/a.c", 10, "value is null"),
            {"message": {"text": "from the wrapper"}, "location": _location("src/a.c", line=20)},
            _thread_step("src/a.c", 40, "dereferenced"),
        ],
    )
    results = _write_import(tmp_path, _sarif(_run("CodeQL", finding)))
    issue = results[0].issues[0]
    assert issue.file == "src/a.c"
    assert issue.line == 40
    assert [(step.file, step.line, step.message) for step in issue.codeFlow] == [
        ("src/a.c", 10, "value is null"),
        ("src/a.c", 20, "from the wrapper"),
        ("src/a.c", 40, "dereferenced"),
    ]
    assert all(step.omitted is None for step in issue.codeFlow)


def test_code_flow_drops_a_step_outside_the_repo(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    finding = _with_flow(
        _finding(rule_id="null-deref", level="warning", message="null", uri="src/a.c", line=4),
        [
            _thread_step("src/a.c", 2, "start"),
            _thread_step("/etc/passwd", 1, "left the tree"),
            _thread_step("../secret.c", 3, "parent escape"),
            _thread_step("src/a.c", 4, "end"),
        ],
    )
    issue = _write_import(tmp_path, _sarif(_run("Clang", finding)))[0].issues[0]
    assert [(step.file, step.line) for step in issue.codeFlow] == [("src/a.c", 2), ("src/a.c", 4)]


def test_code_flow_reads_the_first_flow_and_thread_only(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    (tmp_path / "src" / "b.c").write_text("int y;\n", encoding="utf-8")
    finding = _finding(rule_id="div-zero", level="warning", message="zero", uri="src/a.c", line=8)
    finding["codeFlows"] = [
        {
            "threadFlows": [
                {"locations": [_thread_step("src/a.c", 3, "kept")]},
                {"locations": [_thread_step("src/b.c", 9, "other thread")]},
            ]
        },
        {"threadFlows": [{"locations": [_thread_step("src/b.c", 1, "other flow")]}]},
    ]
    issue = _write_import(tmp_path, _sarif(_run("CodeQL", finding)))[0].issues[0]
    assert [(step.file, step.line, step.message) for step in issue.codeFlow] == [
        ("src/a.c", 3, "kept")
    ]


def test_code_flow_caps_at_twelve_and_keeps_the_ends(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    steps = [_thread_step("src/a.c", index, f"step {index}") for index in range(1, 21)]
    finding = _with_flow(
        _finding(rule_id="leak", level="warning", message="leak", uri="src/a.c", line=20),
        steps,
    )
    flow = _write_import(tmp_path, _sarif(_run("Cppcheck", finding)))[0].issues[0].codeFlow
    assert len(flow) == MAX_CODE_FLOW_STEPS == 12
    assert (flow[0].file, flow[0].line, flow[0].message) == ("src/a.c", 1, "step 1")
    assert (flow[-1].file, flow[-1].line, flow[-1].message) == ("src/a.c", 20, "step 20")
    assert flow[-2].omitted == 9
    assert flow[-2].message == "9 steps omitted"
    assert flow[-2].file == ""
    assert flow[-2].line == 0


def test_code_flow_of_twelve_has_no_omission_note(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    steps = [_thread_step("src/a.c", index, f"step {index}") for index in range(1, 13)]
    finding = _with_flow(
        _finding(rule_id="leak", level="note", message="leak", uri="src/a.c", line=12),
        steps,
    )
    flow = _write_import(tmp_path, _sarif(_run("Cppcheck", finding)))[0].issues[0].codeFlow
    assert len(flow) == 12
    assert all(step.omitted is None for step in flow)
    assert flow[-1].line == 12


def test_code_flow_of_thirteen_notes_the_two_middle_steps(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    steps = [_thread_step("src/a.c", index) for index in range(1, 14)]
    finding = _with_flow(
        _finding(rule_id="leak", level="note", message="leak", uri="src/a.c", line=13),
        steps,
    )
    flow = _write_import(tmp_path, _sarif(_run("Cppcheck", finding)))[0].issues[0].codeFlow
    assert len(flow) == 12
    assert flow[0].line == 1
    assert flow[-1].line == 13
    assert flow[-2].omitted == 2
    assert flow[-2].message == "2 steps omitted"


def test_code_flow_clips_a_long_step_message(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    finding = _with_flow(
        _finding(rule_id="note", level="note", message="n", uri="src/a.c"),
        [_thread_step("src/a.c", 1, "m" * 250)],
    )
    issue = _write_import(tmp_path, _sarif(_run("Semgrep", finding)))[0].issues[0]
    message = issue.codeFlow[0].message
    assert len(message) == 200
    assert message == "m" * 200


def test_missing_or_malformed_code_flow_leaves_the_issue(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    plain = _finding(rule_id="r", level="note", message="plain", uri="src/a.c")
    broken = _finding(rule_id="b", level="note", message="broken", uri="src/a.c")
    broken["codeFlows"] = "not-a-list"
    results = _write_import(tmp_path, _sarif(_run("Semgrep", plain, broken)))
    assert len(results[0].issues) == 2
    assert results[0].issues[0].codeFlow == []
    assert results[0].issues[1].codeFlow == []


def test_issue_json_without_code_flow_loads() -> None:
    issue = Issue.model_validate(
        {
            "severity": "LOW",
            "priority": "P3",
            "category": "demo",
            "file": "a.py",
            "line": 1,
            "title": "t",
            "explanation": "e",
            "recommendedFix": "f",
        }
    )
    assert issue.codeFlow == []


def test_path_is_numbered_in_markdown_and_a_trace_in_html() -> None:
    from repolens.report import render_markdown
    from repolens.report_html import render_full_report_html

    traced = Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="sarif.CodeQL",
        file="src/a.c",
        line=40,
        title="CodeQL: null-deref",
        explanation="Pointer may be null.",
        impact="Imported CodeQL finding (null-deref); confirm exploitability in this codebase.",
        recommendedFix="Remediate per CodeQL rule `null-deref`, then re-scan.",
        codeExample="# Address CodeQL / null-deref\n",
        source="scanner",
        codeFlow=[
            CodeFlowStep(file="src/a.c", line=10, message="value is null"),
            CodeFlowStep(message="2 steps omitted", omitted=2),
            CodeFlowStep(file="src/a.c", line=40, message="dereferenced"),
        ],
    )
    quiet = Issue(
        severity=Severity.LOW,
        priority="P3",
        category="demo",
        file="src/b.c",
        line=1,
        title="No path",
        explanation="Nothing to trace.",
        recommendedFix="Leave it.",
        source="heuristic",
    )
    report = FindingReport(
        confidence=80,
        summary=Summary(high=1, low=1, confirmed=2),
        issues=[traced, quiet],
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "1. `src/a.c:10` — value is null" in markdown
    assert "2. 2 steps omitted" in markdown
    assert "3. `src/a.c:40` — dereferenced" in markdown
    assert markdown.count("- **Path:**") == 1
    page = render_full_report_html(report, markdown=markdown)
    assert page.count('class="trace"') == 1
    assert 'class="omit"' in page
    assert "2 steps omitted" in page
    assert "<code>src/a.c:10</code>" in page
    assert report.schemaVersion == "1.0"
    restored = Issue.model_validate_json(traced.model_dump_json())
    assert restored.codeFlow[-2].omitted == 2
    assert restored.codeFlow[0].file == "src/a.c"
