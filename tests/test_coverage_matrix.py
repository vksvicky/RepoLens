"""Coverage matrix sync against default rule pack (no absolute author paths)."""

from __future__ import annotations

from pathlib import Path

from repolens.coverage import (
    CoverageResult,
    coverage_ids_for_pass,
    evaluate_coverage,
    explain_answered,
    explain_missed_id,
    hollow_pass_note,
    load_coverage_matrix,
    parse_coverage_notes,
    reopen_hollow_bands,
)
from repolens.deep import coverage_checklist_tail, coverage_closure_prompt
from repolens.rules.registry import get_rule, list_rules
from repolens.schema import Issue, Severity


def test_every_coverage_id_has_rule_in_default_pack() -> None:
    matrix = load_coverage_matrix()
    default_ids = {r.id for r in list_rules(include_disabled=True)}
    assert matrix.entries, "coverage matrix must not be empty"
    for entry in matrix.entries:
        assert entry.rule_id, f"{entry.id} missing rule_id"
        assert entry.rule_id in default_ids, (
            f"coverage {entry.id} references unknown rule_id={entry.rule_id!r}"
        )


def test_anchors_resolve_in_rule_body_or_implicit() -> None:
    matrix = load_coverage_matrix()
    for entry in matrix.entries:
        rule = get_rule(entry.rule_id)
        anchor = entry.playbook_anchor
        if anchor is None or anchor == "implicit":
            continue
        assert anchor in rule.body, (
            f"coverage {entry.id} playbook_anchor={anchor!r} not found in rule "
            f"{entry.rule_id!r} body"
        )


def test_no_absolute_author_machine_paths_in_coverage_or_rules() -> None:
    forbidden = "/Users/vivek/Development"
    matrix = load_coverage_matrix()
    for entry in matrix.entries:
        joined = " ".join(
            [entry.id, entry.rule_id, entry.title, entry.playbook_anchor or ""]
        )
        assert forbidden not in joined
        rule = get_rule(entry.rule_id)
        assert forbidden not in rule.body
        assert forbidden not in rule.title

    # Also scan packaged default files under rules/defaults for path leakage
    defaults = Path(__file__).resolve().parents[1] / "src" / "repolens" / "rules" / "defaults"
    if defaults.is_dir():
        for path in defaults.rglob("*"):
            if path.is_file() and path.suffix in {".md", ".json"}:
                text = path.read_text(encoding="utf-8")
                assert forbidden not in text, f"absolute path leaked in {path}"


def test_coverage_ids_for_pass_respects_full_audit_and_enabled() -> None:
    enabled = {"security", "architecture", "reliability"}
    review_scoped = coverage_ids_for_pass(
        "p3", full_audit=False, enabled_rule_ids=enabled
    )
    review_full = coverage_ids_for_pass("p3", full_audit=True, enabled_rule_ids=enabled)
    assert set(review_scoped) <= set(review_full)

    disabled_arch = coverage_ids_for_pass(
        "p3", full_audit=True, enabled_rule_ids={"security", "reliability"}
    )
    matrix = load_coverage_matrix()
    arch_ids = {e.id for e in matrix.entries if e.rule_id == "architecture"}
    assert not (set(disabled_arch) & arch_ids)


def test_parse_coverage_notes_and_evaluate() -> None:
    notes = parse_coverage_notes(
        [
            "coverage:sec.injection: N/A — no SQL layer in pack",
            "unrelated durability note",
            "coverage:arch.testing: N/A — no test suite yet",
        ]
    )
    assert notes["sec.injection"] == "no SQL layer in pack"
    assert notes["arch.testing"] == "no test suite yet"
    assert "unrelated durability note" not in notes

    bare = parse_coverage_notes(
        [
            "arch.iac_cloud: N/A — No infrastructure-as-code detected.",
            "coverage:arch.iac_cloud: N/A — not reviewed",
        ]
    )
    assert bare["arch.iac_cloud"] == "No infrastructure-as-code detected."

    issues = [
        Issue(
            severity=Severity.MEDIUM,
            priority="P1",
            category="sec.repo_hygiene_secrets",
            file="a.py",
            line=1,
            title="Hardcoded token in config",
            explanation="e",
            impact="i",
            recommendedFix="f",
            codeExample="",
        )
    ]
    # Evidence beats a conflicting N/A for the same theme.
    result = evaluate_coverage(
        ["sec.injection", "sec.repo_hygiene_secrets", "arch.testing"],
        issues,
        [
            "coverage:sec.injection: N/A — no SQL layer in pack",
            "coverage:arch.testing: N/A — deferred",
        ],
    )
    assert "sec.injection" in result.na
    assert "arch.testing" in result.na
    assert "sec.repo_hygiene_secrets" in result.covered


def test_bare_na_line_counts_and_beats_a_later_not_reviewed() -> None:
    result = evaluate_coverage(
        ["arch.iac_cloud"],
        [],
        [
            "arch.iac_cloud: N/A — No infrastructure-as-code detected.",
            "coverage:arch.iac_cloud: N/A — not reviewed",
        ],
    )
    assert result.missed == []
    assert "No infrastructure-as-code" in result.na["arch.iac_cloud"]


def test_unanswered_questions_say_what_to_do() -> None:
    """The reader gets a next step. The model line stays out of the sentence."""
    silent = explain_missed_id("arch.blast_radius", [])
    assert "Scoped change blast radius" in silent
    assert "no finding and no fact from this repository" in silent
    assert "Re-run" in silent
    assert "coverage:" not in silent

    scores = explain_missed_id("arch.scores", [])
    assert "1–10 scores" in scores
    assert "architecture, security, maintainability" in scores
    assert scores.index("Production readiness scores") < scores.index("arch.scores")

    rejected = explain_missed_id(
        "arch.licensing",
        ["coverage:arch.licensing: missed — lazy N/A rejected (not reviewed)"],
    )
    assert "Licensing & compliance" in rejected
    assert "not looked at" in rejected
    assert "coverage:" not in rejected

    timed_out = explain_missed_id(
        "arch.scores",
        ["llm.schema_invalid (pass: p3): LLM timed out after 7200s"],
    )
    assert "Production readiness scores" in timed_out
    assert "architecture pass timed out" in timed_out
    assert "Finished passes are kept" in timed_out
    assert "longer --timeout" not in timed_out
    assert "Security, Reliability, and Architecture" in timed_out
    assert "P1, P2, and P3" not in timed_out


def test_checklist_prompt_shows_the_line_shape_without_a_sample_fact() -> None:
    tail = coverage_checklist_tail(["arch.iac_cloud"])
    closure = coverage_closure_prompt(["arch.dry"])
    shape = "coverage:<id>: N/A — <one fact that is true in this repository>"
    assert shape in tail
    assert shape in closure
    assert "Terraform" not in tail
    assert "Terraform" not in closure
    assert "not reviewed" in tail
    assert "not reviewed" in closure


def test_coverage_closure_prompt_names_inventory_facts() -> None:
    prompt = coverage_closure_prompt(
        ["arch.dry"],
        inventory_facts=[
            "Inventory: 12 files, including 8 source files.",
            "Inventory has a CI workflow.",
        ],
    )
    assert "Inventory: 12 files, including 8 source files." in prompt
    assert "Inventory has a CI workflow." in prompt
    assert "Terraform" not in prompt


def test_timed_out_question_does_not_ask_for_a_longer_timeout() -> None:
    text = explain_missed_id(
        "arch.kiss",
        ["llm.schema_invalid (pass: p3): LLM timed out after 7200s talking to qwen"],
    )
    assert "longer --timeout" not in text
    assert "14400" not in text
    assert "architecture pass timed out" in text
    assert "Finished passes are kept" in text


def test_checklist_link_requires_the_theme_or_the_full_id() -> None:
    numpy_path = (
        "Mega-file: .venv-iconfix/lib/python3.14/site-packages/"
        "numpy/testing/_private/utils.py has 2830 lines"
    )
    dedup_path = (
        "Deep nesting: .venv-ml-ci/lib/python3.14/site-packages/"
        "coremltools/converters/mil/mil/passes/defs/cleanup/"
        "const_deduplication.py has 13 deeply indented lines"
    )
    noise = [
        _issue("heuristic.mega_file", numpy_path),
        _issue("heuristic.deep_nesting", dedup_path),
    ]
    result = evaluate_coverage(["arch.testing", "arch.duplication"], noise, [])
    assert result.covered == []
    assert result.missed == ["arch.testing", "arch.duplication"]

    real = _issue("testing.missing_tests", "No tests cover the parser")
    linked = evaluate_coverage(["arch.testing"], [real], [])
    assert linked.covered == ["arch.testing"]
    assert "No tests cover the parser" in explain_answered("arch.testing", [real])

    named = _issue("heuristic.mega_file", "Big file", explanation="see arch.testing")
    by_id = evaluate_coverage(["arch.testing"], [named], [])
    assert by_id.covered == ["arch.testing"]


def test_hollow_security_pass_leaves_its_questions_unanswered() -> None:
    gaps = ["metrics.vacuous_pass_floor_skipped:p1=no_analysis_evidence"]
    result = CoverageResult(
        covered=["sec.deps_cve"],
        na={"sec.injection": "the repository is empty", "arch.dry": "one module"},
        invalid_na={"sec.xss": "not reviewed"},
        missed=[],
    )
    reopened = reopen_hollow_bands(result, gaps)
    assert "sec.injection" in reopened.missed
    assert "sec.xss" in reopened.missed
    assert "sec.xss" not in reopened.invalid_na
    assert "sec.injection" not in reopened.na
    assert reopened.na["arch.dry"] == "one module"
    assert reopened.covered == ["sec.deps_cve"]
    note = explain_missed_id("sec.injection", gaps)
    assert "p1 (security) returned no analysis evidence" in note
    assert "unanswered" in note
    assert hollow_pass_note(gaps, "sec.") is not None
    assert hollow_pass_note(gaps, "arch.") is None
    degraded = ["metrics.vacuous_pass_floor_skipped:p2=pass_degraded"]
    assert "did not finish" in (hollow_pass_note(degraded, "rel.") or "")
    degraded_note = explain_missed_id("rel.edge_cases", degraded)
    assert "p2 (reliability) did not finish" in degraded_note


def _issue(category: str, title: str, explanation: str = "") -> Issue:
    return Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category=category,
        file="a.py",
        line=1,
        title=title,
        explanation=explanation,
        impact="x",
        recommendedFix="y",
    )
