"""Markdown report writer."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from repolens.report import (
    format_duration,
    format_two_lane_headline,
    is_coverage_transport_gap,
    render_code_example_fenced,
    render_markdown,
    report_heading_time,
    report_stamp,
    write_json_report,
    write_markdown_report,
)
from repolens.schema import (
    CoverageBlock,
    FindingReport,
    Issue,
    ProvenanceBlock,
    ScannerRun,
    Severity,
    Summary,
)


def test_omitted_code_example_does_not_render_a_fence() -> None:
    issue = Issue(
        severity=Severity.HIGH,
        priority="P2",
        category="arch.security",
        file="src/repolens/heuristics/transport_tls.py",
        line=1,
        title="Insecure HTTP or weak TLS setting",
        explanation="The check misses an edge.",
        impact="A weak setting can be overlooked.",
        recommendedFix="Check the remaining cases.",
        codeExample="// Model omitted codeExample — verify manually.\n",
        source="llm",
    )
    report = FindingReport(confidence=80, summary=Summary(), issues=[issue])
    text = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    card = text.split("### Reliability · High · Insecure HTTP", 1)[1].split("\n## ", 1)[0]
    assert "Why: The check misses an edge." in card
    assert "Code example" not in card
    assert "```" not in card


def test_issue_heading_names_the_band_and_the_seriousness() -> None:
    issue = Issue(
        severity="MEDIUM",
        priority="P1",
        category="heuristic.gitignore_secrets",
        file="ci.yml",
        line=4,
        title="Hardcoded API key",
        explanation="A key is written in the workflow.",
        recommendedFix="Read the key from the CI secret store.",
        source="heuristic",
    )
    report = FindingReport(confidence=80, summary=Summary(), issues=[issue])
    text = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "### Security · Medium · Hardcoded API key" in text
    assert "## Security" in text
    assert "## P1" not in text
    assert "**Priority:**" not in text
    issue_md = text.split("### Security · Medium · Hardcoded API key", 1)[1].split("\n## ", 1)[0]
    assert "`ci.yml:4` · Confirmed (heuristic) · heuristic.gitignore_secrets" in issue_md
    assert "Why: A key is written in the workflow." in issue_md
    assert "Fix: Read the key from the CI secret store. (if time permits)." in issue_md
    assert "- **Band:**" not in issue_md
    assert "- **Seriousness:**" not in issue_md
    assert "- **Kind:**" not in issue_md
    assert "prefer for `explain`" not in issue_md
    assert "omitted from SARIF" not in issue_md


def test_product_table_links_each_area_to_its_section() -> None:
    report = FindingReport(confidence=40, summary=Summary())
    text = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "[Security](#p1-security)" in text
    assert "[Reliability](#p2-bugs-reliability-performance)" in text
    assert "[Architecture](#p3-architecture-quality)" in text


def test_report_stamp_includes_date_and_time() -> None:
    when = datetime(2026, 8, 5, 14, 30, 45, tzinfo=ZoneInfo("UTC"))
    assert report_stamp(when) == "2026-08-05_1430"
    assert report_heading_time(when) == "2026-08-05 14:30 UTC"


def test_report_stamp_converts_non_utc_to_utc() -> None:
    when = datetime(2026, 8, 5, 15, 30, 0, tzinfo=ZoneInfo("Europe/London"))
    # BST = UTC+1 → 14:30 UTC
    assert report_stamp(when) == "2026-08-05_1430"
    assert report_heading_time(when) == "2026-08-05 14:30 UTC"


def test_two_lane_headline_includes_counts() -> None:
    report = FindingReport(
        confidence=59,
        summary=Summary(critical=0, high=4, medium=28, low=8),
        issues=[],
        provenance=ProvenanceBlock(fastBrainFiles=184, llmPackFiles=26, triageRouting=True),
        durationSeconds=120.0,
    )
    line = format_two_lane_headline(report)
    assert "Fast Brain: 184" in line
    assert "Slow Brain: 26" in line
    assert "Release gate failed" in line


def test_two_lane_headline_includes_lane_seconds_when_present():
    report = FindingReport(
        confidence=70,
        summary=Summary(),
        issues=[],
        provenance=ProvenanceBlock(
            fastBrainFiles=158,
            llmPackFiles=17,
            fastBrainSeconds=2.1,
            llmSeconds=32.0,
        ),
    )
    line = format_two_lane_headline(report)
    assert "2.1s" in line or "2s" in line
    assert "32" in line


def test_format_duration() -> None:
    assert format_duration(None) is None
    assert format_duration(45) == "45s"
    assert format_duration(1094) == "18m 14s (1094s)"
    assert format_duration(3661) == "1h 1m 1s (3661s)"


def test_write_reports_do_not_overwrite_same_day(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=50,
        summary=Summary(),
        issues=[],
    )
    t1 = datetime(2026, 8, 5, 9, 0, 0, tzinfo=ZoneInfo("UTC"))
    t2 = datetime(2026, 8, 5, 15, 45, 12, tzinfo=ZoneInfo("UTC"))
    md1 = write_markdown_report(report, tmp_path, mode="review", when=t1)
    md2 = write_markdown_report(report, tmp_path, mode="review", when=t2)
    js1 = write_json_report(report, tmp_path, when=t1)
    js2 = write_json_report(report, tmp_path, when=t2)
    assert md1 != md2
    assert js1 != js2
    assert md1.name == "gate_review_report_review_2026-08-05_0900.md"
    assert md2.name == "gate_review_report_review_2026-08-05_1545.md"
    assert js1.name == "gate_review_report_review_2026-08-05_0900.json"
    assert "2026-08-05 09:00" in md1.read_text(encoding="utf-8")
    assert "2026-08-05 15:45" in md2.read_text(encoding="utf-8")


def test_sentinel_and_review_reports_use_distinct_filenames(tmp_path: Path) -> None:
    report = FindingReport(confidence=50, summary=Summary(), issues=[])
    when = datetime(2026, 8, 5, 10, 15, tzinfo=ZoneInfo("UTC"))
    md_sent = write_markdown_report(report, tmp_path, mode="sentinel", when=when)
    md_rev = write_markdown_report(report, tmp_path, mode="review", when=when)
    assert md_sent.name == "gate_review_report_sentinel_2026-08-05_1015.md"
    assert md_rev.name == "gate_review_report_review_2026-08-05_1015.md"
    assert md_sent != md_rev


def test_write_markdown_report_includes_sections(tmp_path: Path) -> None:
    report = FindingReport(
        schemaVersion="1.0",
        confidence=70,
        summary=Summary(critical=0, high=1, medium=0, low=0),
        issues=[
            Issue(
                severity=Severity.HIGH,
                priority="P1",
                category="Secrets",
                file="app.py",
                line=3,
                title="Hardcoded API key",
                explanation="Key embedded in source.",
                impact="Credential theft.",
                recommendedFix="Move to environment variable.",
                codeExample='key = os.environ["API_KEY"]',
                fixTiming="immediately",
            )
        ],
        durabilityGaps=["ci"],
        scannerRuns=[ScannerRun(tool="gitleaks", status="ran", findingCount=1)],
        durationSeconds=1094,
    )
    path = write_markdown_report(report, tmp_path, mode="sentinel")
    text = path.read_text(encoding="utf-8")
    _assert_sentinel_header(path, text)
    _assert_sentinel_sections(text)


def _assert_sentinel_header(path: Path, text: str) -> None:
    assert path.name.startswith("gate_review_report_sentinel_")
    assert re.match(
        r"gate_review_report_sentinel_\d{4}-\d{2}-\d{2}_\d{4}\.md$", path.name
    )
    assert "**Generated:**" in text
    assert "**Duration:** 18m 14s (1094s)" in text
    assert "## Gate verdict" in text
    assert "## Finding fields" in text
    assert "Fingerprint" in text
    assert "Occurrence" in text
    assert "**Deterministic gate:** failed (1/1 scanners, 1 critical or high item)." in text
    assert "**Checklist coverage:** 70%." in text
    assert "Hardcoded API key" in text
    assert "key = os.environ" in text


def _assert_sentinel_sections(text: str) -> None:
    assert "## Durability gaps" in text
    assert "## Automated scanners" in text
    assert "gitleaks" in text
    assert "## About" in text
    assert "CycleRunCode Club" in text
    assert "https://cycleruncode.club" in text
    assert "## Disclaimer" in text
    assert "artificial intelligence" in text.lower() or "AI" in text
    assert "as is" in text.lower() or "AS IS" in text
    assert "solely responsible" in text.lower() or "your own risk" in text.lower()
    assert text.index("## About") < text.index("## Disclaimer")


def test_markdown_heading_names_the_reviewed_project(tmp_path: Path) -> None:
    reviewed = Path("/repos/sample-app")
    sha = "abc123def4567890abcdef1234567890abcdef12"
    branch = "main"
    version = "0.1.3"
    report = FindingReport(
        confidence=95,
        summary=Summary(),
        provenance=ProvenanceBlock(
            repoLensVersion=version,
            reviewedPath=str(reviewed),
            gitSha=sha,
            gitBranch=branch,
            dirtyTree=True,
        ),
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(encoding="utf-8")
    head = text.split("## Gate verdict", 1)[0]
    assert head.startswith(f"# Gate review report — {reviewed.name} — ")
    assert f"**Project:** `{reviewed.name}`" in head
    assert f"**Path:** `{reviewed}`" in head
    assert f"**Source:** `Local git · {branch} {sha[:12]} (dirty)`" in head
    assert f"**RepoLens:** `{version}`" in head


def test_render_markdown_includes_gate_adequacy_note() -> None:
    report = FindingReport(
        confidence=75,
        summary=Summary(critical=0, high=1, medium=0, low=0),
        securityAuditConfidence=80,
    )
    md = render_markdown(
        report, mode="review", commit_go="go", push_go="no-go"
    )
    assert "**Deterministic gate:** failed (1 critical or high item)." in md
    assert "**Checklist coverage:** 75%." in md
    assert "how much of the review checklist was answered" in md
    assert "not a decision to commit or push" in md
    assert "Commit go/no-go" not in md
    assert "Push go/no-go" not in md
    assert "docs/faq.md" not in md.split("## Gate verdict", 1)[0]


def test_metrics_includes_fast_brain_without_band_audits(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        issues=[],
        provenance=ProvenanceBlock(fastBrainFiles=286, llmPackFiles=0),
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(
        encoding="utf-8"
    )
    assert "## Metrics" in text
    assert "| Fast Brain files | 286 |" in text
    assert "| LLM pack files | 0 |" in text
    assert "capped at 200" in text
    assert "not the whole tree" in text
    assert "### How these % are calculated" not in text


def test_metrics_and_coverage_explain_formulas(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=47,
        summary=Summary(critical=0, high=1, medium=2, low=3),
        issues=[],
        durationSeconds=4337,
        securityAuditConfidence=100,
        reliabilityAuditConfidence=55,
        architectureAuditConfidence=67,
        coverage=CoverageBlock(
            covered=["sec.injection"],
            na={"sec.xss_csrf": "No web surface"},
            missed=["arch.blast_radius"],
        ),
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(
        encoding="utf-8"
    )
    _assert_formula_scores(text)
    _assert_formula_checklist(text)


def _assert_formula_scores(text: str) -> None:
    assert "How these % are calculated" in text
    assert "Why a score is low" in text
    assert "[Why](#why-a-score-is-low)" in text
    assert "[Review questions](#review-questions)" in text
    assert "Reliability audit 55%" in text
    assert "Medium and Low findings do not change" in text
    assert "**Deterministic gate:** failed" in text
    assert "- **Release gate:**" not in text
    assert "| Release gate | Failed |" not in text
    assert "1 high, 2 medium, 3 low" in text
    assert "| Confirmed items |" not in text
    assert "| Gate critical |" not in text


def _assert_formula_checklist(text: str) -> None:
    assert "| Duration | 1h 12m 17s |" in text
    assert "| Duration | 4337" not in text
    assert "### No finding in this report" in text
    assert "No finding in this report covers this question." in text
    assert "Injection & unsafe code (sec.injection)" in text
    assert "### Out of scope" in text
    assert "XSS / CSRF / web surface (sec.xss_csrf)" in text
    assert "Model: No web surface" in text
    assert "### Open" in text
    assert "Scoped change blast radius" in text
    assert "Re-run so it is answered" not in text
    assert "### N/A" not in text
    assert "### Missed" not in text


def test_markdown_notes_llm_skipped_but_keeps_counts(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=55,
        summary=Summary(),
        issues=[],
        llmSkipped=True,
        durabilityGaps=["LLM skipped: no delta"],
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(
        encoding="utf-8"
    )
    assert "Nothing was recorded." in text
    assert "**LLM:** skipped" in text


def test_markdown_notes_llm_bypassed_triage_over_skipped(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=80,
        summary=Summary(),
        issues=[],
        llmSkipped=True,
        llmBypassed=True,
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(
        encoding="utf-8"
    )
    assert "**LLM:** bypassed (scanners clean at triage floor)" in text
    assert "no fingerprint delta" not in text


def test_markdown_notes_llm_reused(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=75,
        summary=Summary(medium=1),
        issues=[],
        llmSkipped=True,
        llmReusedFrom="2026-08-05T12:00:00+00:00 · qwen:32b",
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(
        encoding="utf-8"
    )
    assert "**LLM:** reused from last successful AI pass" in text
    assert "qwen:32b" in text


def test_durability_gaps_omit_coverage_na_and_missed() -> None:
    assert is_coverage_transport_gap(
        "coverage:sec.xss_csrf: N/A — No web surface"
    )
    assert is_coverage_transport_gap(
        "coverage:arch.testing: missed — neither issue nor N/A"
    )
    assert not is_coverage_transport_gap("ci missing Dependabot")
    assert not is_coverage_transport_gap("llm.schema_invalid:p1")


def test_markdown_durability_section_checkboxes_only_real_gaps(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=40,
        summary=Summary(),
        issues=[],
        durabilityGaps=[
            "coverage:sec.xss_csrf: N/A — No web surface",
            "Add Dependabot / SCA to CI",
            "coverage:arch.testing: missed — neither issue nor N/A",
            "llm.schema_invalid:p2",
        ],
        coverage=CoverageBlock(
            covered=[],
            na={"sec.xss_csrf": "No web surface"},
            missed=["arch.testing"],
        ),
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(
        encoding="utf-8"
    )
    assert "## Durability gaps" in text
    assert "A durability gap is a hole in the next review" in text
    assert "A line that starts with `coverage:`" not in text
    assert "- [ ] Add Dependabot / SCA to CI" in text
    assert "- [ ] llm.schema_invalid:p2" in text
    # Coverage transport stays out of the checkbox list
    assert "coverage:sec.xss_csrf" not in text.split("## Review questions")[0]
    assert "coverage:arch.testing: missed" not in text.split("## Review questions")[0]
    assert "## Review questions" in text
    assert "sec.xss_csrf" in text


def test_render_code_example_strips_nested_fences() -> None:
    nested = "```swift\nlet x = 1\n```"
    fenced = render_code_example_fenced(nested)
    text = "\n".join(fenced)
    assert text.count("```") == 2  # one open, one close — not nested
    assert "let x = 1" in text
    assert "```swift\n```swift" not in text


def test_markdown_report_does_not_nest_code_fences(tmp_path: Path) -> None:
    report = FindingReport(
        confidence=50,
        summary=Summary(medium=1),
        issues=[
            Issue(
                severity=Severity.MEDIUM,
                priority="P3",
                category="rel.edge_cases",
                file="a.swift",
                line=1,
                title="Incomplete function",
                explanation="missing brace",
                impact="",
                recommendedFix="add brace",
                codeExample="```swift\nfunc f() {}\n```",
            )
        ],
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(
        encoding="utf-8"
    )
    # Outer fence only; language tag may appear once inside or on the fence line.
    assert "```\n```swift" not in text
    assert "```\n```\n" not in text
    assert "func f()" in text


def test_floored_pass_labels_na_as_the_models_claim() -> None:
    report = FindingReport(
        confidence=75,
        summary=Summary(),
        coverage=CoverageBlock(
            na={"sec.injection": "The repository does not contain any code."},
        ),
        durabilityGaps=["metrics.vacuous_pass_confidence_floored:p1=75"],
    )
    text = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "### Model said these do not apply" in text
    assert "The confidence floor did not accept these lines as facts" in text
    assert "The repository does not contain any code." in text

    plain = report.model_copy(update={"durabilityGaps": []})
    plain_text = render_markdown(plain, mode="review", commit_go="n/a", push_go="n/a")
    assert "### Out of scope" in plain_text
    assert "### Model said these do not apply" not in plain_text
