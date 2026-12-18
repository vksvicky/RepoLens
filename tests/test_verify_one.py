"""repolens verify re-checks one confirmed Fast Brain finding."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from repolens.cli import app
from repolens.schema import Issue, Severity
from repolens.verify_one import verify_one

runner = CliRunner()


def test_a_review_note_is_refused() -> None:
    issue = Issue(
        severity=Severity.HIGH,
        priority="P2",
        category="rel.edge_cases",
        file="src/app.py",
        line=1,
        title="Edge",
        explanation="Maybe.",
        impact="A miss.",
        recommendedFix="Check it.",
        codeExample="pass",
        source="llm",
        stableId="11111111-1111-1111-1111-111111111111",
    )
    verdict = verify_one(Path("."), issue)
    assert verdict.status == "refused"
    assert "review note" in verdict.detail.lower()


def test_a_runtime_url_is_refused() -> None:
    issue = Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="sarif.AppCheck_NG",
        file="(runtime)",
        line=1,
        title="AppCheck NG: SQLI-001",
        explanation="SQL injection.",
        impact="Imported.",
        recommendedFix="Fix the query.",
        codeExample="# x",
        source="scanner",
        runtimeUrl="https://staging.example/login",
    )
    verdict = verify_one(Path("."), issue)
    assert verdict.status == "refused"
    assert "runtime" in verdict.detail.lower()


def test_a_shorter_mega_file_is_still_present(tmp_path: Path) -> None:
    app = tmp_path / "app.py"
    app.write_text("x = 1\n" * 533, encoding="utf-8")
    issue = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.mega_file",
        file="app.py",
        line=1,
        title="Mega-file: app.py has 553 lines",
        explanation="long",
        recommendedFix="Split it.",
        source="heuristic",
        stableId="22222222-2222-2222-2222-222222222222",
    )
    verdict = verify_one(tmp_path, issue)
    assert verdict.status == "still_present"


def test_a_multi_file_heuristic_is_refused() -> None:
    issue = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.sibling_duplication",
        file="src/a.py",
        line=1,
        title="Sibling duplication candidate",
        explanation="pair",
        recommendedFix="Share it.",
        source="heuristic",
    )
    verdict = verify_one(Path("."), issue)
    assert verdict.status == "refused"
    assert "scanners-only" in verdict.detail


def test_a_path_outside_the_repo_is_refused(tmp_path: Path) -> None:
    issue = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.mega_file",
        file="../outside.py",
        line=1,
        title="Mega-file: outside.py has 600 lines",
        explanation="long",
        recommendedFix="Split it.",
        source="heuristic",
    )
    verdict = verify_one(tmp_path, issue)
    assert verdict.status == "refused"


def test_a_gone_heuristic_is_clear(tmp_path: Path) -> None:
    app = tmp_path / "app.py"
    app.write_text("x = 1\n", encoding="utf-8")
    issue = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.mega_file",
        file="app.py",
        line=1,
        title="Mega-file: app.py has 553 lines",
        explanation="short",
        recommendedFix="Split it.",
        source="heuristic",
    )
    verdict = verify_one(tmp_path, issue)
    assert verdict.status == "gone"


def test_verify_help_names_a_fast_brain_finding() -> None:
    result = runner.invoke(app, ["verify", "--help"])
    assert result.exit_code == 0
    assert "Fast Brain finding" in result.stdout
    assert "No model and no scanner" in result.stdout
