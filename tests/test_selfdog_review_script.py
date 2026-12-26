"""The selfdog script reviews the checkout it lives in."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from repolens.schema import FindingReport, Issue, Severity, Summary

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "selfdog-review.sh"


def test_selfdog_review_runs_the_full_audit_on_this_checkout() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert "set -euo pipefail" in text
    assert 'cd "$(dirname "$0")/.."' in text
    assert 'review_path="${TARGET:-.}"' in text
    assert 'export PYTHONPATH="$PWD/src' in text
    for flag in (
        "--out reports/selfdog-deep",
        "--full",
        "--full-audit",
        "--deep",
        "--scanners gitleaks,semgrep,osv,trivy,checkov",
        "--model qwen2.5-coder:32b",
        "--timeout 7200",
        "--report-html",
        "--git-diff auto",
        "--format both",
        "--scanners-only",
    ):
        assert flag in text
    assert "PatternSorcerer" not in text
    assert '"$@"' in text
    assert "Often an hour or more" in text
    assert "--dry-run" in text
    assert "setup --path" in text
    assert "init --provider ollama" in text
    assert "SELFDOG_COPY" in text
    assert 'exec bash "$copy"' in text
    assert 'read -r -p "Choice [1-7], init, or setup: "' in text
    assert "Choice [1-6]" not in text
    assert "  init" in text
    assert "  setup" in text


def test_selfdog_with_no_arguments_opens_the_menu() -> None:
    result = subprocess.run(
        [str(SCRIPT)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    text = result.stdout
    assert "1  full" in text
    assert "Security, Reliability, and Architecture" in text
    assert "Security only" in text
    assert "7  whole" in text
    assert "Often an hour or more" in text
    assert "--full --full-audit --deep" in text
    assert "2  html" in text
    assert "--report-html" in text
    assert "3  changed" in text
    assert "--git-diff auto" in text
    assert "4  short" in text
    assert "--format both" in text
    assert "5  fast" in text
    assert "--scanners-only" in text
    assert "6  explain" in text
    assert "--explain" in text
    assert "Choice [1-7], init, or setup" in text
    assert "Usage: repolens review" not in result.stderr


def test_selfdog_menu_lists_init_and_setup() -> None:
    result = subprocess.run(
        [str(SCRIPT)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "  init" in result.stdout
    assert "  setup" in result.stdout
    assert "init --provider ollama" in result.stdout


def test_selfdog_html_writes_one_page_for_the_named_report(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(high=1),
        issues=[
            Issue(
                severity=Severity.HIGH,
                priority="P1",
                category="demo",
                file="src/app.py",
                line=4,
                title="Secret in a log line",
                explanation="The log line includes a secret",
                impact="The secret can leak",
                recommendedFix="Remove the secret",
                codeExample="print(1)\n",
                source="scanner",
            )
        ],
    )
    stem = tmp_path / "gate_review_report_review_2026-11-19_1700"
    json_path = stem.with_suffix(".json")
    json_path.write_text(report.model_dump_json(), encoding="utf-8")
    stem.with_suffix(".md").write_text("# Gate review\n", encoding="utf-8")

    result = subprocess.run(
        [str(SCRIPT), "html", str(json_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    page = stem.with_suffix(".html").read_text(encoding="utf-8")
    assert "Secret in a log line" in page
    assert "<style>" in page


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _write_user_config(config_home: Path) -> None:
    path = config_home / "repolens" / "config.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '[model]\nprovider = "ollama"\nmodel = "qwen2.5-coder:32b"\n',
        encoding="utf-8",
    )


def _plan(
    repo: Path,
    choice: str,
    *extra: str,
    config_home: Path | None = None,
    missing_config: bool = False,
) -> list[str]:
    env = os.environ.copy()
    env["SELFDOG_PLAN"] = "1"
    env["TARGET"] = str(repo)
    home = config_home or (repo.parent / "xdg")
    env["XDG_CONFIG_HOME"] = str(home)
    if not missing_config:
        _write_user_config(home)
    result = subprocess.run(
        [str(SCRIPT), choice, *extra],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    return result.stdout.splitlines()


def _repo(tmp_path: Path, *, dirty: bool) -> Path:
    repo = tmp_path / "app"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "a.py")
    _git(repo, "commit", "-m", "init")
    if dirty:
        (repo / "a.py").write_text("x = 2\n", encoding="utf-8")
    return repo


def test_full_follows_a_dirty_tree_and_whole_does_not(tmp_path: Path) -> None:
    repo = _repo(tmp_path, dirty=True)
    full = _plan(repo, "full")
    assert "--git-diff" in full
    assert "auto" in full
    assert "--deep" in full
    assert "--full-audit" in full
    assert "--deep-passes" not in full
    assert "--full" not in full
    whole = _plan(repo, "whole")
    assert "--full" in whole
    assert "--git-diff" not in whole


def test_full_uses_the_whole_pack_when_nothing_changed(tmp_path: Path) -> None:
    repo = _repo(tmp_path, dirty=False)
    full = _plan(repo, "full")
    assert "--full" in full
    assert "--git-diff" not in full


def test_another_tree_writes_its_report_in_that_tree(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    repo.mkdir()
    env = os.environ.copy()
    env["SELFDOG_PLAN"] = "1"
    env["TARGET"] = str(repo)
    env["XDG_CONFIG_HOME"] = str(tmp_path / "xdg")
    result = subprocess.run(
        [str(SCRIPT), "fast"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    lines = result.stdout.splitlines()
    assert "setup" in lines
    assert "init" not in lines
    assert lines[lines.index("--out") + 1] == str(repo.resolve() / "reports")


def test_this_checkout_keeps_its_report_in_selfdog_deep() -> None:
    env = os.environ.copy()
    env["SELFDOG_PLAN"] = "1"
    env.pop("TARGET", None)
    result = subprocess.run(
        [str(SCRIPT), "fast"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    lines = result.stdout.splitlines()
    assert "setup" in lines
    assert lines[lines.index("--out") + 1] == "reports/selfdog-deep"
    result = subprocess.run(
        [str(SCRIPT), "nope"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "full" in result.stdout + result.stderr


def test_selfdog_init_is_a_choice(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    repo.mkdir()
    lines = _plan(repo, "init", "--provider", "ollama", missing_config=True)
    assert lines[0] == "init"
    assert "--provider" in lines
    assert "ollama" in lines


def test_selfdog_setup_is_a_choice(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    repo.mkdir()
    lines = _plan(repo, "setup")
    assert lines == ["setup", "--path", str(repo)]


def test_full_plan_inits_when_user_config_is_missing(tmp_path: Path) -> None:
    repo = _repo(tmp_path, dirty=True)
    lines = _plan(repo, "full", missing_config=True)
    assert lines[0] == "init"
    assert "--provider" in lines
    assert "ollama" in lines
    assert "setup" in lines
    assert "review" in lines


def test_full_plan_skips_init_when_user_config_exists(tmp_path: Path) -> None:
    repo = _repo(tmp_path, dirty=True)
    lines = _plan(repo, "full")
    assert "init" not in lines
    assert lines[0] == "setup"
    assert "review" in lines
