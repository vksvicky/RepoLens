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
