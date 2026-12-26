"""Gitleaks secret values reach the redactor in memory, never the report."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from repolens.config import AdaptiveConfig, DeepConfig, ModelConfig, RepoLensConfig
from repolens.llm.redact import MARKER
from repolens.scanners.gitleaks import run_gitleaks
from repolens.scanners.runner import run_scanners
from repolens.schema import FindingReport, Summary

_AWS = "AKIAIOSFODNN7EXAMPLEKEY"
_GITLEAKS = "repolens.scanners.gitleaks"


def _gitleaks_hit(secret: str = _AWS) -> MagicMock:
    payload = [
        {
            "File": "app.py",
            "StartLine": 1,
            "RuleID": "aws-access-token",
            "Description": "AWS Access Key",
            "Secret": secret,
            "Match": f'KEY = "{secret}"',
        }
    ]
    return MagicMock(returncode=1, stdout=json.dumps(payload), stderr="")


def test_gitleaks_keeps_the_secret_value_off_the_issue(tmp_path: Path) -> None:
    with (
        patch(f"{_GITLEAKS}.resolve_binary", return_value=Path("/bin/gitleaks")),
        patch(f"{_GITLEAKS}.subprocess", MagicMock(run=MagicMock(return_value=_gitleaks_hit()))),
    ):
        result = run_gitleaks(tmp_path)

    assert result.secrets == [_AWS]
    assert _AWS not in result.issues[0].model_dump_json()


def test_gitleaks_without_a_secret_field_collects_nothing(tmp_path: Path) -> None:
    payload = [{"File": "app.py", "StartLine": 1, "RuleID": "generic-api-key"}]
    completed = MagicMock(returncode=1, stdout=json.dumps(payload), stderr="")
    with (
        patch(f"{_GITLEAKS}.resolve_binary", return_value=Path("/bin/gitleaks")),
        patch(f"{_GITLEAKS}.subprocess", MagicMock(run=MagicMock(return_value=completed))),
    ):
        result = run_gitleaks(tmp_path)

    assert result.secrets == []
    assert len(result.issues) == 1


def test_run_scanners_hands_secrets_to_the_caller_only_when_asked(tmp_path: Path) -> None:
    collected: list[str] = []
    with (
        patch(f"{_GITLEAKS}.resolve_binary", return_value=Path("/bin/gitleaks")),
        patch(f"{_GITLEAKS}.subprocess", MagicMock(run=MagicMock(return_value=_gitleaks_hit()))),
    ):
        runs, issues, _gaps = run_scanners(tmp_path, ["gitleaks"], secrets_out=collected)

    assert collected == [_AWS]
    assert runs[0].status == "ran"
    assert _AWS not in json.dumps([issue.model_dump(mode="json") for issue in issues])


def test_a_secret_under_a_skipped_path_is_still_masked(tmp_path: Path) -> None:
    collected: list[str] = []
    with (
        patch(f"{_GITLEAKS}.resolve_binary", return_value=Path("/bin/gitleaks")),
        patch(f"{_GITLEAKS}.subprocess", MagicMock(run=MagicMock(return_value=_gitleaks_hit()))),
    ):
        _runs, issues, _gaps = run_scanners(
            tmp_path, ["gitleaks"], skip_paths=["app.py"], secrets_out=collected
        )

    assert issues == []
    assert collected == [_AWS]


def _empty_report_json() -> str:
    return FindingReport(confidence=70, summary=Summary()).model_dump_json()


def test_a_hosted_review_never_sends_or_writes_the_gitleaks_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from repolens.pipeline import ReviewRun, run_review

    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    (tmp_path / "app.py").write_text(f'KEY = "{_AWS}"\nprint(KEY)\n', encoding="utf-8")
    cfg = RepoLensConfig(
        model=ModelConfig(provider="openai", model="gpt-test", timeout_seconds=30),
        adaptive=AdaptiveConfig(enabled=False),
        deep=DeepConfig(enabled=True),
    )
    prompts: list[str] = []

    def fake_send(prompt, model_cfg, *, client=None, on_delta=None):
        prompts.append(prompt)
        return _empty_report_json()

    with (
        patch(f"{_GITLEAKS}.resolve_binary", return_value=Path("/bin/gitleaks")),
        patch(f"{_GITLEAKS}.subprocess", MagicMock(run=MagicMock(return_value=_gitleaks_hit()))),
        patch("repolens.llm.transport._analyze_openai_compatible", side_effect=fake_send),
    ):
        result = run_review(ReviewRun(
            path=tmp_path,
            mode="review",
            config=cfg,
            out_dir=tmp_path / "out",
            scanners="gitleaks",
            deep=True,
            fmt="both",
        ))

    assert prompts
    assert all(_AWS not in prompt for prompt in prompts)
    assert any(MARKER in prompt for prompt in prompts)
    assert result.report.provenance is not None
    assert result.report.provenance.redactedSecretSpans >= 1
    written = "".join(path.read_text(encoding="utf-8") for path in (tmp_path / "out").iterdir())
    assert _AWS not in written
    assert "Secrets masked before the model" in written


def test_hosted_explain_masks_a_gitleaks_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from repolens.config import RepoLensConfig
    from repolens.explain_prompt import CallExplainLlm, _call_explain_llm
    from repolens.progress import ReviewProgress
    from repolens.scanners.base import ScannerResult
    from repolens.schema import Issue, ScannerRun, Severity

    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    issue = Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="gitleaks",
        file="app.py",
        line=1,
        title="Secret detected",
        explanation="AWS key",
        impact="Credential exposure.",
        recommendedFix="Rotate it.",
        codeExample="value = os.environ['SECRET_NAME']",
    )
    cfg = RepoLensConfig(model=ModelConfig(provider="openai", model="gpt-test", timeout_seconds=30))
    seen: list[str] = []

    def fake_send(prompt, model_cfg, *, client=None, on_delta=None):
        seen.append(prompt)
        return (
            '{"problem":"Secret in source.","impact":"Exposure.",'
            '"solutions":[{"title":"Rotate","tradeoffs":"None"}],'
            '"nextStep":"Rotate the key."}'
        )

    gitleaks = ScannerResult(
        run=ScannerRun(tool="gitleaks", status="ran", findingCount=1),
        secrets=[_AWS],
    )
    with (
        patch("repolens.scanners.gitleaks.run_gitleaks", return_value=gitleaks),
        patch("repolens.llm.transport._analyze_openai_compatible", side_effect=fake_send),
    ):
        _call_explain_llm(
            CallExplainLlm(
                issue=issue,
                outline="",
                excerpt=f'KEY = "{_AWS}"',
                cfg=cfg,
                prog=ReviewProgress(quiet=True),
                provider="openai",
                model_name="gpt-test",
                timeout=30,
                project_root=tmp_path,
            )
        )

    assert seen
    assert _AWS not in seen[0]
    assert MARKER in seen[0]
