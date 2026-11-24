"""CLI commands — dry-run path and version (no LLM network)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from repolens import __version__
from repolens.cli import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_package_version_matches_pyproject() -> None:
    """Cross-check: __version__ stays aligned with pyproject.toml (release hygiene)."""
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["version"] == __version__


def test_review_dry_run_writes_report(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        ["review", "--path", str(tmp_path), "--out", str(out), "--dry-run"],
    )
    assert result.exit_code == 0, result.output
    reports = list(out.glob("gate_review_report_*.md"))
    assert len(reports) == 1
    text = reports[0].read_text(encoding="utf-8")
    assert "dry-run" in text
    assert "- **Command**:" in text
    assert "- **Expanded argv**:" in text
    assert "--dry-run" in text
    assert "Inventory:" in result.output


def test_review_quiet_hides_progress(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    result = runner.invoke(
        app,
        [
            "review",
            "--path",
            str(tmp_path),
            "--out",
            str(tmp_path / "out"),
            "--dry-run",
            "--quiet",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Inventory:" not in result.output
    assert "Source:" not in result.output


def test_review_verbose_shows_sample(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    result = runner.invoke(
        app,
        [
            "review",
            "--path",
            str(tmp_path),
            "--out",
            str(tmp_path / "out"),
            "--dry-run",
            "--verbose",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "sample:" in result.output


def test_model_lock_flags_are_mutually_exclusive(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "review",
            "--path",
            str(tmp_path),
            "--dry-run",
            "--model-lock",
            "--no-model-lock",
        ],
    )
    assert result.exit_code == 2
    assert "cannot be combined" in result.output.lower()


def test_review_quiet_and_verbose_conflict(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["review", "--path", str(tmp_path), "--dry-run", "--quiet", "--verbose"],
    )
    assert result.exit_code == 2
    assert "quiet" in result.output.lower()


def test_sentinel_dry_run(tmp_path: Path) -> None:
    (tmp_path / "x.py").write_text("x=1\n", encoding="utf-8")
    result = runner.invoke(
        app,
        ["sentinel", "--path", str(tmp_path), "--out", str(tmp_path / "r"), "--dry-run"],
    )
    assert result.exit_code == 0, result.output


def test_missing_path_exit_2(tmp_path: Path) -> None:
    result = runner.invoke(app, ["review", "--path", str(tmp_path / "missing"), "--dry-run"])
    assert result.exit_code == 2


def test_init_writes_config(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    with patch("repolens.llm.setup.list_ollama_models", return_value=["qwen2.5:7b"]):
        result = runner.invoke(app, ["init", "--provider", "ollama", "--force"])
    assert result.exit_code == 0, result.output
    cfg = tmp_path / "xdg" / "repolens" / "config.toml"
    assert cfg.is_file()
    text = cfg.read_text(encoding="utf-8")
    assert 'provider = "ollama"' in text
    assert 'model = "qwen2.5:7b"' in text
    assert "Using installed Ollama model" in result.output


def test_init_ollama_respects_explicit_model(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    with patch("repolens.llm.setup.list_ollama_models", return_value=["qwen2.5:7b"]):
        result = runner.invoke(
            app,
            ["init", "--provider", "ollama", "--model", "mistral", "--force"],
        )
    assert result.exit_code == 0, result.output
    text = (tmp_path / "xdg" / "repolens" / "config.toml").read_text(encoding="utf-8")
    assert 'model = "mistral"' in text


def test_review_no_provider_prints_init_hints(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    (tmp_path / "app.py").write_text("print(1)\n", encoding="utf-8")
    with patch("repolens.llm.setup.detect_ollama", return_value=True):
        result = runner.invoke(
            app,
            ["review", "--no-fallback", "--path", str(tmp_path), "--out", str(tmp_path / "out")],
        )
    assert result.exit_code == 4, result.output
    assert "No model provider configured." in result.output
    assert "Detected Ollama" in result.output


def test_review_no_provider_auto_fallback(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    (tmp_path / "app.py").write_text("print(1)\n", encoding="utf-8")
    with patch("repolens.llm.setup.detect_ollama", return_value=False):
        result = runner.invoke(
            app,
            ["sentinel", "--path", str(tmp_path), "--out", str(tmp_path / "out")],
        )
    assert result.exit_code == 0, result.output
    assert "Fallback:" in result.output


def test_review_empty_path_exit_2() -> None:
    result = runner.invoke(app, ["review", "--path", "", "--dry-run"])
    assert result.exit_code == 2, result.output
    assert "--path is empty" in result.output


def test_export_prints_path(tmp_path: Path) -> None:
    report = tmp_path / "gate_review_report_2026-08-04.md"
    report.write_text("# report\n", encoding="utf-8")
    result = runner.invoke(app, ["export", str(report)])
    assert result.exit_code == 0
    assert "Report:" in result.output
    assert report.name in result.output.replace("\n", "")


def test_github_and_path_conflict(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["review", "--path", str(tmp_path), "--github", "o/r", "--dry-run"],
    )
    assert result.exit_code == 2
    assert "exactly one" in result.output.lower() or "Source error" in result.output


def test_github_dry_run_mocked(tmp_path: Path, monkeypatch) -> None:
    from unittest.mock import patch

    from repolens.sources import ResolvedSource

    fake = ResolvedSource(root=tmp_path, ephemeral=True, label="github:o/r")
    (tmp_path / "a.py").write_text("x=1\n", encoding="utf-8")
    out = tmp_path / "reports-out"
    with (
        patch("repolens.cli.commands_review_support.resolve_source", return_value=fake),
        patch("repolens.cli.commands_review.cleanup_source") as cleanup,
    ):
        result = runner.invoke(
            app,
            ["review", "--github", "o/r", "--out", str(out), "--dry-run"],
        )
    assert result.exit_code == 0, result.output
    cleanup.assert_called()
    assert list(out.glob("gate_review_report_*.md"))


def test_hf_and_github_conflict() -> None:
    result = runner.invoke(
        app,
        ["review", "--github", "o/r", "--hf", "org/model", "--dry-run"],
    )
    assert result.exit_code == 2


def _command_option_names(command: str) -> set[str]:
    """Flag names registered on a Typer subcommand (render-independent)."""
    from typer.main import get_command

    click_app = get_command(app)
    cmd = click_app.commands[command]
    names: set[str] = set()
    for param in cmd.params:
        names.update(getattr(param, "opts", ()) or ())
        names.update(getattr(param, "secondary_opts", ()) or ())
    return names


def test_review_help_includes_deep_flags() -> None:
    names = _command_option_names("review")
    assert "--deep" in names
    assert "--no-deep" in names
    assert "--resume" in names
    assert "--no-resume" in names
    assert "--role-packs" in names
    assert "--no-role-packs" in names
    result = runner.invoke(app, ["review", "--help"])
    assert result.exit_code == 0
    # Rendered help can vary by Rich/Click; registration is the contract.


def test_sentinel_and_architecture_help_include_deep() -> None:
    for cmd in ("sentinel", "architecture"):
        names = _command_option_names(cmd)
        assert "--deep" in names, cmd
        assert "--no-deep" in names, cmd
        result = runner.invoke(app, [cmd, "--help"])
        assert result.exit_code == 0, result.output


def test_print_summary_includes_gate_adequacy_one_liner() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.report import GATE_ADEQUACY_ONE_LINER
    from repolens.schema import FindingReport, Summary

    report = FindingReport(
        confidence=75,
        summary=Summary(critical=0, high=1, medium=0, low=0),
        securityAuditConfidence=80,
        rawCriticalHighCount=3,
        rawTotalFindings=5,
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=120)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(75, 10, report, dry_run=False)
    out = buf.getvalue()
    assert "Gate confidence in the table" in out
    assert "how complete this review was" in out
    assert "* Gate confidence" not in out
    assert GATE_ADEQUACY_ONE_LINER not in out
    assert "Unique Critical/High" not in out
    assert "Same issue, counted once" in out
    assert "2 extra reports of issues already counted above" in out
    assert "not retained" not in out
    assert "tool rows evaluated" not in out
    assert "1 high" in out
    assert out.count("Release gate failed.") == 1


def test_print_summary_names_the_reviewed_project() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import FindingReport, ProvenanceBlock, Summary

    reviewed = Path("/repos/sample-app")
    sha = "abc123def4567890abcdef1234567890abcdef12"
    branch = "main"
    report = FindingReport(
        confidence=95,
        summary=Summary(),
        provenance=ProvenanceBlock(
            reviewedPath=str(reviewed),
            gitSha=sha,
            gitBranch=branch,
            dirtyTree=False,
            repoLensVersion="0.1.3",
        ),
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=120)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(95, 105, report, dry_run=False)
    out = buf.getvalue()
    assert out.startswith(f"Reviewed: {reviewed.name} · {reviewed}")
    assert reviewed.name in out
    assert str(reviewed) in out
    assert sha[:12] in out
    assert "clean" in out
    assert "Local git" in out


def test_print_summary_names_model_notes_outside_the_gate_counts() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import FindingReport, Issue, Severity, Summary

    note = Issue(
        severity=Severity.HIGH,
        priority="P2",
        category="arch.readability_complexity",
        file="src/app.py",
        line=4,
        title="Function is overly complex",
        explanation="The model estimated a high score.",
        impact="harder to change",
        recommendedFix="split",
        codeExample="def smaller():\n    return 1\n",
        source="llm",
    )
    report = FindingReport(confidence=95, summary=Summary(), issues=[note])
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(95, 10, report, dry_run=False)
    text = buf.getvalue()
    sentence = "Has issues. Read the notes before calling this code good."
    assert text.count(sentence) == 1
    assert "Yes. 1 issue." in text
    assert "For leadership" not in text
    assert "For architects" not in text
    assert "For developers" not in text
    assert "What to fix" not in text
    assert "Scanner gate" not in text
    assert "Release gate did not fail." in text
    assert "Review completeness 95%." in text
    assert "Issues identified" not in text
    assert "Function is overly complex" not in text
    assert "P2 Reliability" in text
    assert "P1 Security" in text
    assert "P3 Architecture" in text
    assert "Gate confidence" in text
    assert "Summary" in text
    assert "Read the notes before the release decision" in text
    assert "Gate high" not in text
    assert "2 high" not in text


def _listed_note(index: int, *, severity: str = "LOW", source: str = "llm") -> object:
    from repolens.schema import Issue

    return Issue(
        severity=severity,
        priority="P2",
        category="rel.edge_cases",
        file=f"src/note_{index}.py",
        line=index + 1,
        title=f"Listed note {index}",
        explanation="A model note.",
        impact="harder to change",
        recommendedFix="Read it in the report.",
        source=source,
    )


def _summary_text(report: object) -> str:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod

    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(90, 10, report, dry_run=False)  # type: ignore[arg-type]
    return buf.getvalue()


def test_print_summary_lists_fewer_than_ten_issues_and_counts_from_ten() -> None:
    from repolens.schema import FindingReport, Summary

    listed = FindingReport(
        confidence=90,
        summary=Summary(),
        issues=[_listed_note(i) for i in range(9)],
    )
    listed_text = _summary_text(listed)
    assert "Yes. 9 issues." in listed_text
    assert "Issues identified" not in listed_text
    assert "Same issues: 9 Low" in listed_text
    assert "Listed note 0" not in listed_text
    assert "Listed note 8" not in listed_text
    assert "Each issue is listed in the report." not in listed_text

    counted = FindingReport(
        confidence=90,
        summary=Summary(),
        issues=[
            _listed_note(0, severity="MEDIUM", source="heuristic"),
            *[_listed_note(i) for i in range(1, 10)],
        ],
    )
    counted_text = _summary_text(counted)
    assert "Yes. 10 issues." in counted_text
    assert "1 confirmed item, 9 review notes." in counted_text
    assert counted_text.count("1 confirmed item, 9 review notes.") == 1
    assert "Same issues: 1 Medium · 9 Low" in counted_text
    assert counted_text.count("Yes. 10 issues.") == 1
    assert "Each issue is listed in the report." not in counted_text
    assert "Listed note 0" not in counted_text
    assert "Listed note 9" not in counted_text


def test_print_summary_counts_suppressed_rows() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import FindingReport, Issue, Severity, Summary, SuppressedIssue

    issue = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="Security",
        file="a.py",
        line=1,
        title="Ignored advisory",
        explanation="Accepted.",
        recommendedFix="None required.",
    )
    report = FindingReport(
        confidence=70,
        summary=Summary(),
        suppressedIssues=[
            SuppressedIssue(issue=issue, reason="accepted risk", mechanism="ignore_file")
        ],
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=120)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(70, 1, report, dry_run=False)
    assert "Suppressed" in buf.getvalue()
    assert ".repolens-ignore" in buf.getvalue()


def test_print_summary_explains_each_missed_checklist_id() -> None:
    from io import StringIO

    from rich.console import Console

    from repolens.cli import export as export_mod
    from repolens.schema import CoverageBlock, FindingReport, Summary

    report = FindingReport(
        confidence=19,
        summary=Summary(),
        architectureAuditConfidence=57,
        coverage=CoverageBlock(missed=["arch.dry"]),
    )
    buf = StringIO()
    fake = Console(file=buf, force_terminal=False, width=160)
    with patch.object(export_mod, "console", fake):
        export_mod._print_summary(19, 10, report, dry_run=False)
    out = buf.getvalue()
    assert "Questions the review did not finish:" in out
    assert out.index("Gate confidence in the table") < out.index(
        "Questions the review did not finish:"
    )
    assert "DRY (Don't Repeat Yourself)" in out
    assert "Re-run" in out
