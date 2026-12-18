"""Review questions: open rows are the checklist; other groups name their source."""

from __future__ import annotations

from pathlib import Path

from repolens.report import render_markdown
from repolens.report_checklist import _is_clean_bill
from repolens.schema import CoverageBlock, FindingReport, Issue, Summary


def _question_issue(**kwargs: object) -> Issue:
    fields: dict[str, object] = {
        "severity": "MEDIUM",
        "priority": "P1",
        "category": "rel.concurrency",
        "file": "src/repolens/heuristics/gitignore_secrets.py",
        "line": 10,
        "title": "placeholder",
        "explanation": "Measured in this file.",
        "recommendedFix": "See the finding.",
        "source": "heuristic",
    }
    fields.update(kwargs)
    return Issue(**fields)


def test_review_questions_keep_only_the_open_rows_as_a_checklist() -> None:
    report = FindingReport(
        confidence=55,
        summary=Summary(),
        issues=[
            _question_issue(
                category="heuristic.gitignore_secrets",
                title="Hardcoded API key",
                priority="P1",
                source="heuristic",
            ),
            _question_issue(
                category="rel.concurrency",
                title="No concurrency issues detected in gitignore_secrets.py",
                priority="P3",
                source="llm",
            ),
        ],
        coverage=CoverageBlock(
            missed=["rel.error_recovery"],
            covered=[
                "sec.repo_hygiene_secrets",
                "sec.deps_supply_chain",
                "rel.concurrency",
            ],
            coveredNotes={
                "sec.deps_supply_chain": (
                    "OSV and Trivy ran. The supply-chain section records that result."
                ),
            },
            na={"arch.a11y": "The repository does not contain any frontend code."},
        ),
    )
    text = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "## Review questions" in text
    assert "## Checklist" not in text
    assert (
        "1 open · 1 tied to a finding · 1 closed by a measurement · "
        "1 closed by a review note · 1 marked out of scope"
    ) in text
    assert (
        "- [ ] Error recovery & resilience (rel.error_recovery). "
        "No finding and no measured fact closed this question."
    ) in text
    assert "Finding: “Hardcoded API key” · Security · Medium." in text
    assert "OSV and Trivy ran." in text
    assert "The note does not ask for a fix." in text
    assert "Model: The repository does not contain any frontend code." in text
    assert "apply its recommended fix" not in text
    assert "Re-run so it is answered" not in text
    open_at = text.index("### Open")
    tied_at = text.index("### Tied to a finding")
    measured_at = text.index("### Closed by a measurement")
    note_at = text.index("### Closed by a review note")
    scope_at = text.index("### Out of scope")
    assert open_at < tied_at < measured_at < note_at < scope_at
    assert _is_clean_bill(
        _question_issue(
            title="No concurrency issues detected in gitignore_secrets.py",
            source="llm",
        )
    )
    for title in (
        "No authentication on admin endpoint",
        "No rate limiting",
        "No timeout on HTTP client",
        "No TLS verification",
    ):
        assert not _is_clean_bill(_question_issue(title=title, source="llm"))


def test_contradicted_na_is_an_open_question() -> None:
    report = FindingReport(
        confidence=55,
        summary=Summary(),
        coverage=CoverageBlock(
            missed=["sec.config_env"],
            missedNotes={"sec.config_env": "Inventory contradicts N/A."},
            na={"arch.pwa": "This repository has no web app."},
        ),
        durabilityGaps=[
            "hallucination_residual:sec.config_env: inventory contradicts N/A "
            "(no configuration or environment-specific settings)"
        ],
    )
    text = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    open_at = text.index("### Open")
    scope_at = text.index("### Out of scope")
    scope_end = text.find("\n## ", scope_at)
    open_block = text[open_at:scope_at]
    scope_block = text[scope_at:scope_end]
    assert "sec.config_env" in open_block
    assert "Inventory contradicts N/A." in open_block
    assert "sec.config_env" not in scope_block


def test_dropped_finding_is_not_described_as_still_in_the_report() -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        issues=[
            _question_issue(
                category="heuristic.mega_file",
                title="Mega-file: src/repolens/report_html.py has 553 lines",
                priority="P2",
            ),
            _question_issue(
                category="arch.dry",
                title="Repeated block",
                priority="P3",
            ),
        ],
        coverage=CoverageBlock(
            covered=["arch.readability_complexity", "arch.solid_srp", "arch.dry"]
        ),
    )
    text = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "A finding in this report covers this question" not in text
    tied = text.split("### Tied to a finding", 1)[1].split("### ", 1)[0]
    assert "arch.dry" in tied
    assert "Repeated block" in tied
    assert "arch.readability_complexity" not in tied
    assert "arch.solid_srp" not in tied
    assert "No finding in this report covers this question." in text
    for cid in ("arch.readability_complexity", "arch.solid_srp"):
        assert cid in text


def test_sample_report_uses_the_band_names_and_review_questions() -> None:
    root = Path(__file__).resolve().parents[1]
    sample = (root / "reports/samples/sample_audit_report.md").read_text(encoding="utf-8")
    assert "## Security" in sample
    assert "## Review questions" in sample
    assert sample.index("## Plan to fix") < sample.index("## Security")
    assert sample.index("## Review questions") < sample.index("## Metrics")
    assert "### Fix before launch" in sample
    assert "## Checklist" not in sample
    assert "## P1 —" not in sample
