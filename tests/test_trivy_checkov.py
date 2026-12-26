"""Phase 6.1: Trivy / Checkov JSON parsers and runner wiring."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

from repolens.plugins import KNOWN_PLUGINS, catalog
from repolens.scanners.checkov import parse_checkov_report, run_checkov
from repolens.scanners.runner import _RUNNERS, parse_scanners_flag
from repolens.scanners.trivy import parse_trivy_report, run_trivy
from repolens.schema import Severity


def _trivy_vuln() -> dict:
    return {
        "VulnerabilityID": "CVE-2024-0001",
        "PkgName": "demo",
        "InstalledVersion": "1.0.0",
        "FixedVersion": "1.0.1",
        "Severity": "HIGH",
        "Title": "Demo vuln",
        "Description": "Bad package",
    }


def _trivy_misconfig() -> dict:
    return {
        "ID": "DS002",
        "Title": "Image user should not be root",
        "Description": "Running as root",
        "Severity": "MEDIUM",
        "PrimaryURL": "https://example.com/ds002",
        "CauseMetadata": {"StartLine": 12, "EndLine": 12},
    }


def test_parse_trivy_vulnerabilities_and_misconfigs() -> None:
    payload = {
        "Results": [
            {
                "Target": "requirements.txt",
                "Class": "lang-pkgs",
                "Type": "pip",
                "Vulnerabilities": [_trivy_vuln()],
            },
            {
                "Target": "Dockerfile",
                "Class": "config",
                "Type": "dockerfile",
                "Misconfigurations": [_trivy_misconfig()],
            },
        ]
    }
    issues = parse_trivy_report(payload)
    assert len(issues) == 2
    vuln = next(i for i in issues if "CVE-2024-0001" in i.title)
    assert vuln.severity == Severity.HIGH
    assert vuln.category == "trivy"
    assert vuln.file == "requirements.txt"
    assert "demo" in vuln.recommendedFix
    mis = next(i for i in issues if "DS002" in i.title)
    assert mis.severity == Severity.MEDIUM
    assert mis.file == "Dockerfile"
    assert mis.line == 12


def test_parse_trivy_skips_bad_rows_and_fills_missing_fix() -> None:
    """Non-dict rows are ignored; missing versions and bad line metadata stay safe."""
    payload = {
        "Results": [
            "not-a-result",
            {
                "Target": "go.mod",
                "Vulnerabilities": [
                    "skip",
                    {"Severity": "LOW", "Description": "unfixed"},
                ],
                "Misconfigurations": [
                    {"CauseMetadata": "bad", "Description": "no url"},
                    {"CauseMetadata": {"StartLine": "nope"}, "AvdID": "AVD-1"},
                ],
            },
        ]
    }
    issues = parse_trivy_report(payload)
    assert len(issues) == 3
    vuln = next(i for i in issues if i.advisoryId == "CVE")
    assert "non-vulnerable version" in vuln.recommendedFix
    assert vuln.installedVersion is None
    assert vuln.fixedVersion is None
    assert all(i.line == 1 for i in issues if i.advisoryId is None)


def test_parse_checkov_failed_checks() -> None:
    payload = {
        "results": {
            "failed_checks": [
                {
                    "check_id": "CKV_AWS_20",
                    "check_name": "S3 Bucket has an ACL defined which allows public READ access",
                    "file_path": "/tmp/repo/infra/s3.tf",
                    "repo_file_path": "/infra/s3.tf",
                    "file_line_range": [4, 10],
                    "severity": "HIGH",
                    "guideline": "https://docs.bridgecrew.io/docs/s3_20-public-access",
                }
            ]
        }
    }
    issues = parse_checkov_report(payload, root=Path("/tmp/repo"))
    assert len(issues) == 1
    issue = issues[0]
    assert issue.severity == Severity.HIGH
    assert issue.category == "checkov"
    assert issue.file == "infra/s3.tf"
    assert issue.line == 4
    assert "CKV_AWS_20" in issue.title


def test_run_trivy_skipped_when_missing() -> None:
    with patch("repolens.scanners.trivy.resolve_binary", return_value=None):
        result = run_trivy(Path("."))
    assert result.run.status == "skipped"
    assert result.issues == []


def _completed(code: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=["trivy"], returncode=code, stdout=stdout, stderr=stderr
    )


def test_run_trivy_reports_process_and_json_failures(tmp_path: Path) -> None:
    binary = tmp_path / "trivy"
    with (
        patch("repolens.scanners.trivy.resolve_binary", return_value=binary),
        patch(
            "repolens.scanners.trivy.subprocess.run",
            return_value=_completed(2, stderr="boom"),
        ),
    ):
        failed = run_trivy(tmp_path)
    assert failed.run.status == "failed"
    assert "boom" in (failed.run.detail or "")

    with (
        patch("repolens.scanners.trivy.resolve_binary", return_value=binary),
        patch("repolens.scanners.trivy.subprocess.run", return_value=_completed(0, stdout="")),
    ):
        empty = run_trivy(tmp_path)
    assert empty.run.status == "ran"
    assert empty.run.findingCount == 0

    with (
        patch("repolens.scanners.trivy.resolve_binary", return_value=binary),
        patch(
            "repolens.scanners.trivy.subprocess.run",
            return_value=_completed(0, stdout="not-json"),
        ),
    ):
        bad = run_trivy(tmp_path)
    assert bad.run.status == "failed"
    assert bad.run.detail == "invalid JSON output"

    with (
        patch("repolens.scanners.trivy.resolve_binary", return_value=binary),
        patch(
            "repolens.scanners.trivy.subprocess.run",
            return_value=_completed(1, stdout="[]"),
        ),
    ):
        listed = run_trivy(tmp_path)
    assert listed.run.status == "ran"
    assert listed.run.findingCount == 0

    payload = (
        '{"Results":[{"Target":"req.txt","Vulnerabilities":['
        '{"VulnerabilityID":"CVE-1","PkgName":"demo","Severity":"HIGH"}]}]}'
    )
    with (
        patch("repolens.scanners.trivy.resolve_binary", return_value=binary),
        patch(
            "repolens.scanners.trivy.subprocess.run",
            return_value=_completed(0, stdout=payload),
        ),
    ):
        found = run_trivy(tmp_path)
    assert found.run.status == "ran"
    assert found.run.findingCount == 1
    assert found.issues[0].advisoryId == "CVE-1"


def test_run_checkov_skipped_when_missing() -> None:
    with patch("repolens.scanners.checkov.resolve_binary", return_value=None):
        result = run_checkov(Path("."))
    assert result.run.status == "skipped"


def test_run_checkov_reports_process_empty_and_json_failures(tmp_path: Path) -> None:
    binary = tmp_path / "checkov"
    with (
        patch("repolens.scanners.checkov.resolve_binary", return_value=binary),
        patch(
            "repolens.scanners.checkov.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=["checkov"], returncode=2, stdout="", stderr="boom"
            ),
        ),
    ):
        failed = run_checkov(tmp_path)
    assert failed.run.status == "failed"
    assert "boom" in (failed.run.detail or "")

    with (
        patch("repolens.scanners.checkov.resolve_binary", return_value=binary),
        patch(
            "repolens.scanners.checkov.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=["checkov"], returncode=0, stdout="", stderr=""
            ),
        ),
    ):
        empty = run_checkov(tmp_path)
    assert empty.run.status == "ran"
    assert empty.run.findingCount == 0

    with (
        patch("repolens.scanners.checkov.resolve_binary", return_value=binary),
        patch(
            "repolens.scanners.checkov.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=["checkov"], returncode=0, stdout="not-json", stderr=""
            ),
        ),
    ):
        bad = run_checkov(tmp_path)
    assert bad.run.status == "failed"
    assert bad.run.detail == "invalid JSON output"


def test_run_checkov_parses_failed_checks(tmp_path: Path) -> None:
    payload = {
        "results": {
            "failed_checks": [
                {
                    "check_id": "CKV_AWS_20",
                    "check_name": "public read",
                    "repo_file_path": "/infra/s3.tf",
                    "file_line_range": [4, 10],
                    "severity": "HIGH",
                }
            ]
        }
    }
    with (
        patch("repolens.scanners.checkov.resolve_binary", return_value=tmp_path / "checkov"),
        patch(
            "repolens.scanners.checkov.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=["checkov"],
                returncode=1,
                stdout=json.dumps(payload),
                stderr="",
            ),
        ),
    ):
        result = run_checkov(tmp_path)
    assert result.run.status == "ran"
    assert result.run.findingCount == 1
    assert result.issues[0].file == "infra/s3.tf"


def test_parse_checkov_list_payload_and_bad_line_range() -> None:
    payload = [
        {
            "results": {
                "failed_checks": [
                    {
                        "check_id": "CKV_1",
                        "file_path": "/outside/main.tf",
                        "file_line_range": ["nope"],
                    },
                    "skip-me",
                ]
            }
        },
        "skip-block",
    ]
    issues = parse_checkov_report(payload, root=Path("/tmp/repo"))
    assert len(issues) == 1
    assert issues[0].line == 1
    assert issues[0].file == "outside/main.tf"


def test_catalog_and_runners_include_trivy_checkov() -> None:
    cat = catalog()
    assert "trivy" in cat
    assert "checkov" in cat
    assert set(KNOWN_PLUGINS) >= {"gitleaks", "semgrep", "osv", "trivy", "checkov"}
    for plat, spec in cat["trivy"].items():
        assert spec.sha256 and len(spec.sha256) == 64, plat
    assert all(s.kind == "pip" for s in cat["checkov"].values())
    assert "trivy" in _RUNNERS
    assert "checkov" in _RUNNERS


def test_parse_scanners_flag_accepts_trivy_checkov() -> None:
    tools = parse_scanners_flag(
        "trivy,checkov",
        config_enabled=["gitleaks", "semgrep", "osv"],
    )
    assert tools == ["trivy", "checkov"]


def test_format_scanner_evidence_for_prompt() -> None:
    from repolens.scanners.evidence import format_scanner_evidence_for_prompt
    from repolens.schema import Issue

    text = format_scanner_evidence_for_prompt(
        [
            Issue(
                severity=Severity.HIGH,
                priority="P1",
                category="trivy",
                file="Dockerfile",
                line=1,
                title="DS002 Image user",
                explanation="root",
                impact="privilege",
                recommendedFix="USER nonroot",
                codeExample="USER app",
            )
        ]
    )
    assert "Scanner evidence" in text
    assert "DS002" in text
    assert "Dockerfile" in text
