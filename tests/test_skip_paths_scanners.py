"""Skip paths hide scanner findings and appear in the report."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from repolens.config import DeepConfig, ModelConfig, RepoLensConfig, ScannersConfig
from repolens.pipeline import ReviewRun, run_review
from repolens.report_provenance import _render_provenance_section
from repolens.scanners.base import ScannerResult
from repolens.scanners.checkov import run_checkov
from repolens.scanners.gitleaks import run_gitleaks
from repolens.scanners.runner import run_scanners
from repolens.scanners.semgrep import run_semgrep
from repolens.scanners.trivy import run_trivy
from repolens.schema import FindingReport, Issue, ProvenanceBlock, ScannerRun, Severity, Summary


def _issue(file: str) -> Issue:
    return Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="semgrep",
        file=file,
        line=1,
        title="eval",
        explanation="eval",
        impact="eval",
        recommendedFix="remove eval",
        codeExample="eval(x)\n",
        source="scanner",
    )


def test_scanner_findings_under_skip_paths_are_dropped(tmp_path: Path) -> None:
    kept = _issue("src/app.py")
    skipped = _issue(".obsidian/plugins/tex.js")
    runner = MagicMock(
        return_value=ScannerResult(
            run=ScannerRun(tool="semgrep", status="ran", findingCount=2),
            issues=[kept, skipped],
        )
    )
    with patch("repolens.scanners.runner._RUNNERS", {"semgrep": runner}):
        _runs, issues, _gaps = run_scanners(
            tmp_path,
            ["semgrep"],
            skip_paths=["**/.obsidian/**"],
        )
    assert [issue.file for issue in issues] == ["src/app.py"]
    runner.assert_called_once()
    assert runner.call_args.kwargs.get("skip_paths") == ["**/.obsidian/**"]


def test_skip_gap_is_not_repeated_when_already_named() -> None:
    from types import SimpleNamespace

    from repolens.pipeline.run_finish import _note_active_skip_paths

    report = FindingReport(
        confidence=80,
        summary=Summary(),
        durabilityGaps=["Skipped paths: **/.obsidian/**"],
    )
    state = SimpleNamespace(
        skip_globs=["**/.obsidian/**"],
        cfg=SimpleNamespace(deep=SimpleNamespace(skip_paths=[])),
        report=report,
    )
    _note_active_skip_paths(state)  # type: ignore[arg-type]
    assert report.durabilityGaps == ["Skipped paths: **/.obsidian/**"]


def test_provenance_and_durability_name_active_skip_paths() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        provenance=ProvenanceBlock(skipPaths=["**/.obsidian/**"]),
        durabilityGaps=["Skipped paths: **/.obsidian/**"],
    )
    text = "\n".join(_render_provenance_section(report))
    assert "Skipped paths" in text
    assert "**/.obsidian/**" in text


def test_review_records_skip_paths_in_provenance_and_durability(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / ".repolens.toml").write_text(
        '[deep]\nskip_paths = ["**/.obsidian/**"]\n',
        encoding="utf-8",
    )
    cfg = RepoLensConfig(
        model=ModelConfig(provider=None),
        scanners=ScannersConfig(enabled=["gitleaks"]),
        deep=DeepConfig(skip_paths=["**/.obsidian/**"]),
    )
    fake_run = ScannerRun(tool="gitleaks", status="ran", findingCount=0)
    with patch(
        "repolens.pipeline.run_collect.run_scanners",
        return_value=([fake_run], [], []),
    ):
        result = run_review(
            ReviewRun(
                path=tmp_path,
                mode="sentinel",
                config=cfg,
                out_dir=tmp_path / "reports",
                scanners_only=True,
                scanners="gitleaks",
            )
        )
    assert result.report.provenance is not None
    assert result.report.provenance.skipPaths == ["**/.obsidian/**"]
    assert "Skipped paths: **/.obsidian/**" in result.report.durabilityGaps
    markdown = result.markdown_path.read_text(encoding="utf-8")  # type: ignore[union-attr]
    assert "Skipped paths" in markdown
    assert "**/.obsidian/**" in markdown


def test_semgrep_checkov_and_trivy_pass_skip_paths(tmp_path: Path) -> None:
    skip = ["**/.obsidian/**"]
    empty = MagicMock(returncode=0, stdout="{}", stderr="")
    with (
        patch("repolens.scanners.semgrep.resolve_binary", return_value=Path("/bin/semgrep")),
        patch("repolens.scanners.semgrep.subprocess.run", return_value=empty) as semgrep_run,
    ):
        run_semgrep(tmp_path, skip_paths=skip)
    assert "--exclude" in semgrep_run.call_args.args[0]
    assert "**/.obsidian/**" in semgrep_run.call_args.args[0]

    checkov_empty = MagicMock(returncode=0, stdout="", stderr="")
    with (
        patch("repolens.scanners.checkov.resolve_binary", return_value=Path("/bin/checkov")),
        patch(
            "repolens.scanners.checkov.subprocess.run",
            return_value=checkov_empty,
        ) as checkov_run,
    ):
        run_checkov(tmp_path, skip_paths=skip)
    assert "--skip-path" in checkov_run.call_args.args[0]
    assert "**/.obsidian/**" in checkov_run.call_args.args[0]

    trivy_empty = MagicMock(returncode=0, stdout=json.dumps({"Results": []}), stderr="")
    with (
        patch("repolens.scanners.trivy.resolve_binary", return_value=Path("/bin/trivy")),
        patch("repolens.scanners.trivy.subprocess.run", return_value=trivy_empty) as trivy_run,
    ):
        run_trivy(tmp_path, skip_paths=skip)
    assert "--skip-dirs" in trivy_run.call_args.args[0]
    assert "**/.obsidian/**" in trivy_run.call_args.args[0]


def test_gitleaks_drops_skipped_findings_and_keeps_secrets(tmp_path: Path) -> None:
    secret_kept = "AKIAIOSFODNN7EXAMPLEKEY"
    secret_skipped = "skipped-secret-value-99"
    payload = [
        {
            "File": "app.py",
            "StartLine": 1,
            "RuleID": "aws-access-token",
            "Description": "AWS Access Key",
            "Secret": secret_kept,
        },
        {
            "File": ".obsidian/plugins/token.txt",
            "StartLine": 2,
            "RuleID": "generic-api-key",
            "Description": "Generic API Key",
            "Secret": secret_skipped,
        },
    ]
    completed = MagicMock(returncode=1, stdout=json.dumps(payload), stderr="")
    with (
        patch("repolens.scanners.gitleaks.resolve_binary", return_value=Path("/bin/gitleaks")),
        patch("repolens.scanners.gitleaks.subprocess.run", return_value=completed),
    ):
        result = run_gitleaks(tmp_path, skip_paths=["**/.obsidian/**"])

    assert [issue.file for issue in result.issues] == ["app.py"]
    assert result.run.findingCount == 1
    assert secret_kept in result.secrets
    assert secret_skipped in result.secrets
