"""Phase 5.2 — Core + Extended theme registry and report breakdown."""

from __future__ import annotations

from pathlib import Path

from repolens.coverage import coverage_ids_for_pass, evaluate_coverage, load_coverage_matrix
from repolens.report import write_json_report, write_markdown_report
from repolens.report_html import render_full_report_html
from repolens.schema import (
    CoverageBlock,
    FindingReport,
    Issue,
    Severity,
    Summary,
)
from repolens.themes import (
    CORE_THEME_IDS,
    EXTENDED_THEME_IDS,
    HEURISTIC_TO_THEME,
    canonicalize_coverage_id,
    theme_id_for_category,
)


def test_coverage_matrix_has_core_and_extended_packs() -> None:
    matrix = load_coverage_matrix()
    by_id = {e.id: e for e in matrix.entries}
    for cid in CORE_THEME_IDS:
        assert cid in by_id, f"missing Core theme {cid}"
        assert by_id[cid].pack == "core"
    for cid in EXTENDED_THEME_IDS:
        assert cid in by_id, f"missing Extended theme {cid}"
        assert by_id[cid].pack == "extended"
    # Deprecated coarse ids must not remain as scored theme rows
    for deprecated in (
        "arch.structure",
        "arch.code_quality",
        "arch.security_surface",
        "sec.secrets",
        "sec.deps_config",
        "sec.practice_review",
    ):
        assert deprecated not in by_id


def test_canonicalize_and_heuristic_theme_map() -> None:
    assert canonicalize_coverage_id("sec.secrets") == "sec.repo_hygiene_secrets"
    assert canonicalize_coverage_id("sec.deps_config") == "sec.deps_supply_chain"
    assert theme_id_for_category("heuristic.mega_file") == "arch.structure_size"
    assert theme_id_for_category("heuristic.sibling_duplication") == "arch.duplication"
    assert theme_id_for_category("heuristic.gitignore_secrets") == (
        "sec.repo_hygiene_secrets"
    )
    assert theme_id_for_category("heuristic.ci_gaps") == "arch.ci_durability"
    assert theme_id_for_category("quality.near_clone") == "arch.dry"
    assert theme_id_for_category("arch.import_cycle") == "arch.solid_dip"
    assert theme_id_for_category("quality.complexity") == "arch.kiss"
    assert theme_id_for_category("testing.missing_tests") == "arch.testing"
    assert theme_id_for_category("testing.scenario_gap") == "arch.testing"
    for principle in (
        "arch.dry",
        "arch.kiss",
        "arch.solid_srp",
        "arch.solid_ocp",
        "arch.solid_lsp",
        "arch.solid_isp",
        "arch.solid_dip",
    ):
        assert principle in EXTENDED_THEME_IDS
    assert set(HEURISTIC_TO_THEME.values()) <= (CORE_THEME_IDS | EXTENDED_THEME_IDS)


def test_evaluate_coverage_aliases_and_heuristic_categories() -> None:
    issues = [
        Issue(
            severity=Severity.MEDIUM,
            priority="P2",
            category="heuristic.gitignore_secrets",
            file=".gitignore",
            line=1,
            title="Secrets hygiene gap",
            explanation="env files not ignored",
            impact="",
            recommendedFix="ignore .env",
            codeExample="",
        )
    ]
    result = evaluate_coverage(
        ["sec.repo_hygiene_secrets", "sec.injection"],
        issues,
        [],
    )
    # Heuristic category maps → covered for repo hygiene
    assert "sec.repo_hygiene_secrets" in result.covered
    # Alias N/A on old id should apply to canonical id when present in wanted
    result2 = evaluate_coverage(
        ["sec.repo_hygiene_secrets"],
        [],
        ["coverage:sec.secrets: N/A — no secret material in pack"],
    )
    assert "sec.repo_hygiene_secrets" in result2.na


def test_report_does_not_carry_a_theme_list(tmp_path: Path) -> None:
    """Checklist is the only coverage list. JSON, Markdown, and HTML share it."""
    report = FindingReport(
        confidence=60,
        summary=Summary(),
        issues=[],
        coverage=CoverageBlock(
            covered=["arch.structure_size"],
            na={"arch.database": "no persistence layer"},
            missed=["sec.injection"],
        ),
    )
    text = write_markdown_report(report, tmp_path, mode="review").read_text(encoding="utf-8")
    page = render_full_report_html(report)
    payload = write_json_report(report, tmp_path / "report.json").read_text(encoding="utf-8")
    assert "## Theme breakdown" not in text
    assert "## Theme breakdown" not in page
    assert "— 3 findings" not in text
    assert "no persistence layer" in text
    assert "sec.injection" in text
    assert '"themes"' not in payload
    assert "arch.structure_size" in payload


def test_coverage_ids_for_pass_includes_new_core_themes() -> None:
    enabled = {"security", "architecture", "reliability"}
    p1 = coverage_ids_for_pass("p1", full_audit=False, enabled_rule_ids=enabled)
    assert "sec.repo_hygiene_secrets" in p1
    assert "sec.transport_tls" in p1
    assert "sec.data_exposure" in p1
    assert "sec.secrets" not in p1
    p3 = coverage_ids_for_pass("p3", full_audit=False, enabled_rule_ids=enabled)
    assert "arch.structure_size" in p3
    assert "arch.duplication" in p3
    assert "arch.database" not in p3  # full_audit_only
    p3_full = coverage_ids_for_pass("p3", full_audit=True, enabled_rule_ids=enabled)
    assert "arch.database" in p3_full
    assert "arch.observability" in p3_full
