"""Inventory evidence drops a whole-repo N/A a diff slice cannot honestly make."""

from __future__ import annotations

from pathlib import Path

from repolens.coverage_model import CoverageResult
from repolens.inventory import FileEntry
from repolens.na_truth import evict_contradicted_na, reject_false_na_claims
from repolens.report import checklist_completeness, render_markdown
from repolens.report_html import render_full_report_html
from repolens.schema import CoverageBlock, FindingReport, ProvenanceBlock, Summary


def _entry(relative: str) -> FileEntry:
    return FileEntry(path=Path(relative), relative=relative, size=1, priority_band=1)


def _na(cid: str, reason: str) -> str:
    return f"coverage:{cid}: N/A — {reason}"


def _kept(out: list[str], cid: str) -> bool:
    prefix = f"coverage:{cid}:"
    return any(gap.startswith(prefix) for gap in out)


def test_license_file_rejects_licensing_na() -> None:
    out = reject_false_na_claims(
        [_na("arch.licensing", "No licence files or compliance checks")],
        [_entry("LICENSE")],
    )
    assert not _kept(out, "arch.licensing")
    assert any(gap.startswith("hallucination_residual:arch.licensing") for gap in out)


def test_readme_or_docs_rejects_documentation_na() -> None:
    reason = "No additional documentation beyond CHANGELOG"
    readme = reject_false_na_claims(
        [_na("arch.documentation", reason)],
        [_entry("README.md")],
    )
    docs = reject_false_na_claims(
        [_na("arch.documentation", reason)],
        [_entry("docs/guide.md")],
    )
    changelog = reject_false_na_claims(
        [_na("arch.documentation", reason)],
        [_entry("CHANGELOG.md")],
    )
    assert not _kept(readme, "arch.documentation")
    assert not _kept(docs, "arch.documentation")
    assert _kept(changelog, "arch.documentation")


def test_workflow_container_action_and_terraform_reject_iac_and_build_na() -> None:
    gaps = [
        _na("arch.iac_cloud", "No IaC, containers, or CI workflow files"),
        _na("sec.build_release", "No build or release process configuration"),
    ]
    for relative in (
        ".github/workflows/ci.yml",
        "Dockerfile",
        "action.yml",
        "infra/main.tf",
    ):
        out = reject_false_na_claims(gaps, [_entry(relative)])
        assert not _kept(out, "arch.iac_cloud"), relative
        assert not _kept(out, "sec.build_release"), relative


def test_pyproject_rejects_config_and_build_but_not_iac() -> None:
    gaps = [
        _na("sec.config_env", "No configuration management or env var handling"),
        _na("sec.build_release", "No build or release process configuration"),
        _na("arch.iac_cloud", "No IaC, containers, or CI workflow files"),
    ]
    out = reject_false_na_claims(gaps, [_entry("pyproject.toml")])
    assert not _kept(out, "sec.config_env")
    assert not _kept(out, "sec.build_release")
    assert _kept(out, "arch.iac_cloud")


def test_config_py_and_env_example_reject_config_na() -> None:
    reason = "No configuration management or env var handling"
    for relative in ("src/repolens/config.py", ".env.example", ".repolens.toml"):
        out = reject_false_na_claims([_na("sec.config_env", reason)], [_entry(relative)])
        assert not _kept(out, "sec.config_env"), relative


def test_clean_bill_is_not_out_of_scope() -> None:
    out = reject_false_na_claims(
        [_na("sec.injection", "No evidence of injection vulnerabilities")],
        [],
    )
    assert not _kept(out, "sec.injection")
    assert any(gap.startswith("hallucination_residual:sec.injection") for gap in out)


def test_source_file_rejects_no_code_and_documentation_only_na() -> None:
    entries = [_entry("src/repolens/sarif_import.py")]
    no_code = reject_false_na_claims(
        [_na("arch.duplication", "There are no code files to check for duplication")],
        entries,
    )
    docs_only = reject_false_na_claims(
        [_na("sec.repo_hygiene_secrets", "primarily a documentation project")],
        entries,
    )
    assert not _kept(no_code, "arch.duplication")
    assert not _kept(docs_only, "sec.repo_hygiene_secrets")
    assert any(gap.startswith("hallucination_residual:arch.duplication") for gap in no_code)


def test_readme_alone_does_not_reject_a_no_code_na() -> None:
    out = reject_false_na_claims(
        [_na("arch.duplication", "There are no code files to check for duplication")],
        [_entry("README.md")],
    )
    assert _kept(out, "arch.duplication")


def test_source_file_rejects_no_source_code_and_single_readme_na() -> None:
    entries = [_entry("src/repolens/report_html.py"), _entry("README.md")]
    source = reject_false_na_claims(
        [_na("arch.dry", "DRY cannot be assessed as there is no source code.")],
        entries,
    )
    readme = reject_false_na_claims(
        [
            _na(
                "arch.readability_complexity",
                "The repository contains a single README file with no source code, "
                "thus readability and complexity are not applicable.",
            )
        ],
        entries,
    )
    only_one = reject_false_na_claims(
        [
            _na(
                "arch.duplication",
                "There is only one file in the repository, so duplication cannot be assessed.",
            )
        ],
        entries,
    )
    assert not _kept(source, "arch.dry")
    assert not _kept(readme, "arch.readability_complexity")
    assert not _kept(only_one, "arch.duplication")
    assert any(gap.startswith("hallucination_residual:arch.dry") for gap in source)


def test_inventory_facts_name_source_ci_tests_licence_and_docs() -> None:
    from repolens.na_truth import inventory_facts_for_closure

    facts = inventory_facts_for_closure(
        [
            _entry("src/app.py"),
            _entry(".github/workflows/ci.yml"),
            _entry("tests/test_app.py"),
            _entry("LICENSE"),
            _entry("README.md"),
        ]
    )
    assert facts[0] == "Inventory: 5 files, including 2 source files."
    assert "Inventory has a CI workflow, container, or infrastructure file." in facts
    assert "Inventory has test files." in facts
    assert "Inventory has a licence file." in facts
    assert "Inventory has a README or docs." in facts


def test_inventory_facts_stay_short_for_a_readme_only_tree() -> None:
    from repolens.na_truth import inventory_facts_for_closure

    facts = inventory_facts_for_closure([_entry("README.md")])
    assert facts == [
        "Inventory: 1 files, including 0 source files.",
        "Inventory has a README or docs.",
    ]
    kept = reject_false_na_claims(
        ["Two-Lane: Fast Brain sees 1 file(s)", _na("arch.pwa", "No browser UI")],
        [_entry("README.md")],
    )
    assert kept[0].startswith("Two-Lane:")
    assert _kept(kept, "arch.pwa")


def test_readme_alone_keeps_a_no_source_code_na() -> None:
    out = reject_false_na_claims(
        [_na("arch.dry", "DRY cannot be assessed as there is no source code.")],
        [_entry("README.md")],
    )
    assert _kept(out, "arch.dry")


def test_workflow_rejects_ci_durability_na() -> None:
    out = reject_false_na_claims(
        [_na("arch.ci_durability", "There are no CI/CD configurations provided")],
        [_entry(".github/workflows/ci.yml")],
    )
    assert not _kept(out, "arch.ci_durability")
    assert any(gap.startswith("hallucination_residual:arch.ci_durability") for gap in out)


def test_real_cli_out_of_scope_stays() -> None:
    out = reject_false_na_claims(
        [_na("arch.pwa", "No browser UI")],
        [_entry("LICENSE"), _entry("README.md"), _entry("pyproject.toml")],
    )
    assert _kept(out, "arch.pwa")
    assert not any(gap.startswith("hallucination_residual:arch.pwa") for gap in out)


def test_file_past_the_old_sample_still_rejects() -> None:
    entries = [_entry(f"src/pad_{index}.py") for index in range(80)]
    entries.append(_entry("LICENSE"))
    out = reject_false_na_claims(
        [_na("arch.licensing", "No licence files")],
        entries,
    )
    assert not _kept(out, "arch.licensing")


def test_auth_path_past_the_old_sample_still_rejects() -> None:
    entries = [_entry(f"src/pad_{index}.py") for index in range(80)]
    entries.append(_entry("src/auth/login.py"))
    out = reject_false_na_claims(
        [_na("sec.auth", "no authentication code present")],
        entries,
    )
    assert not _kept(out, "sec.auth")
    assert any(gap.startswith("hallucination_residual:sec.auth") for gap in out)


def _scoped(report_na: dict[str, str], *, packed: int | None, scanned: int | None) -> str:
    provenance = None
    if packed is not None or scanned is not None:
        provenance = ProvenanceBlock(llmPackFiles=packed, fastBrainFiles=scanned)
    report = FindingReport(
        confidence=40,
        summary=Summary(),
        coverage=CoverageBlock(na=report_na),
        provenance=provenance,
    )
    return render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")


def test_out_of_scope_names_the_diff_slice() -> None:
    text = _scoped({"arch.pwa": "No browser UI"}, packed=3, scanned=1304)
    heading = text.index("### Out of scope")
    note = (
        "Model: rows reflect the 3 files sent to the model in this diff, "
        "not the whole 1,304-file tree."
    )
    assert note in text[heading:]
    assert text.index(note) < text.index("No browser UI")


def test_out_of_scope_stays_quiet_when_the_model_saw_the_tree() -> None:
    text = _scoped({"arch.pwa": "No browser UI"}, packed=1304, scanned=1304)
    assert "### Out of scope" in text
    assert "rows reflect the" not in text


def test_out_of_scope_slice_line_is_visible_outside_the_html_fold() -> None:
    report = FindingReport(
        confidence=40,
        summary=Summary(),
        coverage=CoverageBlock(na={"arch.pwa": "No browser UI"}),
        provenance=ProvenanceBlock(llmPackFiles=1, fastBrainFiles=1304),
    )
    html = render_full_report_html(report)
    note = "Model: rows reflect the 1 file sent to the model in this diff"
    assert note in html
    assert html.index(note) < html.index("<summary>Out of scope</summary>")


_CONTRADICTED = (
    "sec.authn_authz",
    "sec.config_env",
    "sec.build_release",
    "arch.iac_cloud",
    "arch.licensing",
    "arch.documentation",
)


def test_inventory_contradiction_moves_na_to_missed() -> None:
    na = {cid: "does not apply to this repository" for cid in _CONTRADICTED}
    na["arch.pwa"] = "No browser UI"
    na.update({f"arch.extra_{index}": "out of scope" for index in range(37)})
    covered = [f"sec.item_{index}" for index in range(8)]
    gaps = [
        f"hallucination_residual:{cid}: inventory contradicts N/A (no such files)"
        for cid in _CONTRADICTED
    ]
    out = evict_contradicted_na(
        CoverageResult(covered=covered, na=na),
        gaps,
    )
    assert set(_CONTRADICTED).isdisjoint(out.na)
    assert out.na["arch.pwa"] == "No browser UI"
    assert list(out.missed) == list(_CONTRADICTED)
    report = FindingReport(
        confidence=40,
        summary=Summary(),
        coverage=CoverageBlock(
            covered=list(out.covered),
            na=dict(out.na),
            missed=list(out.missed),
        ),
    )
    assert checklist_completeness(report) == 88


def test_coverage_closure_na_is_rechecked_against_inventory(tmp_path: Path) -> None:
    """Coverage closure sees no source pack. A no-code N/A it writes is still false."""
    from unittest.mock import MagicMock, patch

    from repolens.config import RepoLensConfig
    from repolens.pipeline.deep_exec_coverage import _run_coverage_closure_if_needed
    from repolens.pipeline.deep_job import DeepJob

    source = tmp_path / "src" / "app.py"
    source.parent.mkdir()
    source.write_text("print(1)\n", encoding="utf-8")
    workflow = tmp_path / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("name: ci\n", encoding="utf-8")
    entries = [
        FileEntry(path=source, relative="src/app.py", size=9, priority_band=1),
        FileEntry(
            path=workflow,
            relative=".github/workflows/ci.yml",
            size=8,
            priority_band=1,
        ),
    ]
    report = FindingReport(confidence=80, summary=Summary())
    coverage = CoverageResult(missed=["arch.dry", "arch.ci_durability"])

    def fake_closure(current, missed, **_kwargs):
        current.durabilityGaps = list(current.durabilityGaps) + [
            "coverage:arch.dry: N/A — DRY cannot be assessed as there is no source code.",
            "coverage:arch.ci_durability: N/A — Continuous integration configurations "
            "are not present in the repository.",
        ]
        return current

    with (
        patch("repolens.llm.model_lock.bind_lock_context", return_value="tok"),
        patch("repolens.llm.model_lock.reset_lock_context"),
        patch(
            "repolens.pipeline.deep_pass._apply_coverage_closure",
            side_effect=fake_closure,
        ),
        patch("repolens.pipeline.pass_resume.snapshot_finished"),
    ):
        after_report, after = _run_coverage_closure_if_needed(
            DeepJob(
                report=report,
                coverage=coverage,
                unique_ids=["arch.dry", "arch.ci_durability"],
                cfg=RepoLensConfig(),
                prog=MagicMock(),
                raw_dir=tmp_path,
                root=tmp_path,
                files=entries,
                parts=[],
                heur_issues=[],
                finished_labels=[],
                out_dir=None,
                fmt="md",
                mode="review",
                report_when=None,
                full_audit=True,
                change_set=None,
            )
        )
    assert "arch.dry" not in after.na
    assert "arch.ci_durability" not in after.na
    assert "arch.dry" in after.missed
    assert "arch.ci_durability" in after.missed
    assert any(
        gap.startswith("hallucination_residual:arch.dry")
        for gap in after_report.durabilityGaps
    )


def test_stamp_writes_the_contradiction_as_the_open_reason() -> None:
    from repolens.pipeline.deep_exec_coverage import _stamp_coverage_and_themes
    from repolens.pipeline.deep_job import DeepJob

    class _Prog:
        def phase(self, _text: str) -> None:
            return None

    cid = "sec.config_env"
    report = FindingReport(
        confidence=95,
        summary=Summary(),
        durabilityGaps=[
            f"hallucination_residual:{cid}: inventory contradicts N/A (no configuration)"
        ],
    )
    stamped = _stamp_coverage_and_themes(
        DeepJob(
            report=report,
            coverage=CoverageResult(
                na={cid: "No configuration is managed here", "arch.pwa": "No UI"},
            ),
            pass_confidences={},
            prog=_Prog(),
            unique_ids=[cid, "arch.pwa"],
        )
    )
    assert stamped.coverage is not None
    assert cid in stamped.coverage.missed
    assert cid not in stamped.coverage.na
    assert stamped.coverage.na["arch.pwa"] == "No UI"
    assert stamped.coverage.missedNotes[cid] == "Inventory contradicts N/A."
