"""--changed-only fails the gate on files in the change-set."""

from __future__ import annotations

from typer.testing import CliRunner

from repolens.cli import app
from repolens.schema import FindingReport, Issue, Severity, Summary
from repolens.triage import fail_on_triggered

runner = CliRunner()


def _high(
    file: str,
    *,
    status: str,
    line: int = 10,
    category: str = "heuristic.mega_file",
) -> Issue:
    return Issue(
        severity=Severity.HIGH,
        priority="P2",
        category=category,
        file=file,
        line=line,
        title=f"High in {file}",
        explanation="Measured.",
        impact="The gate can fail the release.",
        recommendedFix="Split it.",
        codeExample="def smaller():\n    return 1\n",
        source="heuristic",
        diffStatus=status,  # type: ignore[arg-type]
    )


def _report(*issues: Issue) -> FindingReport:
    return FindingReport(confidence=70, summary=Summary(high=len(issues)), issues=list(issues))


def test_changed_only_keeps_older_findings_out_of_the_gate() -> None:
    baseline = _high("src/old.py", status="baseline", line=1)
    fresh = _high("src/new.py", status="new", line=1)
    lockfile = _high("uv.lock", status="new", line=1, category="osv")
    held = _report(baseline)
    assert fail_on_triggered(held, "HIGH", changed_only=True) is False
    assert held.issues == [baseline]
    assert fail_on_triggered(held, "HIGH", changed_only=False) is True
    assert fail_on_triggered(_report(baseline, fresh), "HIGH", changed_only=True) is True
    assert fail_on_triggered(_report(lockfile), "HIGH", changed_only=True) is True


def test_review_help_names_changed_only() -> None:
    result = runner.invoke(app, ["review", "--help"])
    assert result.exit_code == 0
    assert "--changed-only" in result.stdout
