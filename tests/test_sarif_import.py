# tests/test_sarif_import.py
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from repolens.config import ModelConfig, RepoLensConfig, ScannersConfig
from repolens.pipeline import ReviewRun, run_review
from repolens.sarif_import import (
    SarifImportError,
    SarifImportResult,
    load_many_sarif,
    load_sarif_issues,
    scanner_runs_from_imports,
)
from repolens.schema import Issue, ScannerRun, Severity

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


def test_ci_docs_import_ast_grep_kics_nuclei_and_zap() -> None:
    text = (Path(__file__).resolve().parents[1] / "docs" / "ci.md").read_text(encoding="utf-8")
    assert "ast-grep scan --format sarif" in text
    assert "kics scan -p" in text
    assert "--report-formats sarif" in text
    assert 'import-sarif "$TARGET/reports/ast-grep.sarif.json"' in text
    assert 'import-sarif "$TARGET/reports/results.sarif"' in text
    assert "nuclei -u" in text
    assert "-sarif-export" in text
    assert 'import-sarif "$TARGET/reports/nuclei.sarif"' in text
    assert "template: sarif-json" in text
    assert "zap.sh -cmd -autorun" in text
    assert 'import-sarif "$TARGET/reports/zap.sarif.json"' in text
    assert "RepoLens does not run Nuclei or ZAP" in text
    assert "AppCheck NG" in text
    assert "(runtime)" in text


def test_sibling_docs_name_the_wave_facts() -> None:
    root = Path(__file__).resolve().parents[1]
    scanners = (root / "docs" / "scanners.md").read_text(encoding="utf-8")
    which = (root / "docs" / "which-command.md").read_text(encoding="utf-8")
    atlas = (root / "docs" / "command-atlas.md").read_text(encoding="utf-8")
    faq = (root / "docs" / "faq.md").read_text(encoding="utf-8")
    sample = (root / "reports" / "samples" / "sample_audit_report.md").read_text(encoding="utf-8")
    menu = (root / "scripts" / "selfdog-review.sh").read_text(encoding="utf-8")
    for page in (scanners, which, atlas):
        assert "Nuclei" in page
        assert "ZAP" in page
        assert "AppCheck NG" in page
    assert "imported by" in faq
    assert "one title is a prefix of the other" in faq
    assert "(imported by 3)" in sample
    assert "docs/ci.md" in menu
    assert "repolens graph map" in menu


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


def _appcheck_sarif(uri: str) -> dict:
    return _sarif(
        _run(
            "AppCheck NG",
            _finding(
                rule_id="SQLI-001",
                message="SQL injection on the login form.",
                uri=uri,
            ),
        )
    )


def _write_sarif(tmp_path: Path, name: str, uri: str) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(_appcheck_sarif(uri)), encoding="utf-8")
    return path


def test_https_location_is_a_runtime_finding_not_a_fake_path(tmp_path: Path) -> None:
    path = _write_sarif(tmp_path, "appcheck.sarif.json", "https://staging.example/login")
    results = load_sarif_issues(path, root=tmp_path)
    assert len(results) == 1
    issue = results[0].issues[0]
    assert issue.file == "(runtime)"
    assert issue.runtimeUrl == "https://staging.example/login"
    assert "https:/" not in issue.file
    assert issue.severity == Severity.HIGH
    assert "login" in issue.title


def test_runtime_url_drops_userinfo_query_and_fragment(tmp_path: Path) -> None:
    path = _write_sarif(
        tmp_path,
        "appcheck.sarif.json",
        "https://user:secret@staging.example/login?token=abc#frag",
    )
    issue = load_sarif_issues(path, root=tmp_path)[0].issues[0]
    assert issue.runtimeUrl == "https://staging.example/login"
    assert "secret" not in issue.runtimeUrl
    assert "token" not in issue.runtimeUrl
    assert "secret" not in issue.title


def test_two_urls_with_the_same_rule_do_not_share_a_stable_id(tmp_path: Path) -> None:
    from repolens.issue_ids import stamp_issue_ids

    first = load_sarif_issues(
        _write_sarif(tmp_path, "one.sarif.json", "https://staging.example/login"),
        root=tmp_path,
    )[0].issues[0]
    second = load_sarif_issues(
        _write_sarif(tmp_path, "two.sarif.json", "https://staging.example/search"),
        root=tmp_path,
    )[0].issues[0]
    stamped = stamp_issue_ids([first, second])
    assert first.file == "(runtime)"
    assert second.file == "(runtime)"
    assert first.runtimeUrl != second.runtimeUrl
    assert stamped[0].stableId != stamped[1].stableId


def test_code_flow_https_step_is_not_a_fake_path(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("pass\n", encoding="utf-8")
    payload = _appcheck_sarif("src/app.py")
    payload["runs"][0]["results"][0]["codeFlows"] = [
        {
            "threadFlows": [
                {
                    "locations": [
                        {
                            "location": {
                                "physicalLocation": {
                                    "artifactLocation": {
                                        "uri": "https://staging.example/login"
                                    }
                                }
                            }
                        }
                    ]
                }
            ]
        }
    ]
    path = tmp_path / "flow.sarif.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    issue = load_sarif_issues(path, root=tmp_path)[0].issues[0]
    assert all(not step.file.startswith("https:") for step in issue.codeFlow)
