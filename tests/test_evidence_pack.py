"""M&A evidence pack zip (#105)."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from repolens.cli import app
from repolens.evidence_pack import (
    EVIDENCE_MEMBERS,
    build_evidence_pack,
    resolve_evidence_inputs,
)
from repolens.schema import (
    FindingReport,
    GraphBlock,
    Issue,
    ProvenanceBlock,
    Severity,
    Summary,
    SupplyChainBlock,
)

runner = CliRunner()


def _write_report_bundle(
    tmp_path: Path,
    *,
    with_sbom: bool = True,
    issues: list[Issue] | None = None,
    licenses: list[str] | None = None,
    graph: GraphBlock | None = None,
) -> Path:
    """Create a minimal reports dir with md/json/sarif (+ optional sbom)."""
    out = tmp_path / "reports"
    out.mkdir(parents=True)
    stem = "gate_review_report_review_2026-10-09_1200"
    (out / f"{stem}.md").write_text("# Gate review\n\nsample\n", encoding="utf-8")
    report = FindingReport(
        confidence=88,
        summary=Summary(high=1),
        provenance=ProvenanceBlock(
            repoLensVersion="0.1.1",
            gitSha="abc123",
            model="gpt-4.1-mini",
            provider="openai",
            scannerTools=["gitleaks", "semgrep"],
            scannerDigests={"gitleaks": "deadbeef"},
            promptTemplateHash="tmplhash",
            journalTipHash="tiphash",
            dirtyTree=False,
        ),
        supplyChain=SupplyChainBlock(
            sbomPath=str(out / "sbom.cdx.json") if with_sbom else None,
            sbomFormat="cyclonedx" if with_sbom else None,
            licenses=list(licenses or []),
        ),
        issues=list(issues or []),
        graph=graph,
    )
    (out / f"{stem}.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    (out / f"{stem}.sarif.json").write_text(
        json.dumps({"version": "2.1.0", "runs": []}), encoding="utf-8"
    )
    if with_sbom:
        (out / "sbom.cdx.json").write_text(
            json.dumps({"bomFormat": "CycloneDX", "specVersion": "1.5"}),
            encoding="utf-8",
        )
    return out / f"{stem}.md"


def test_resolve_inputs_from_markdown_sibling_artifacts(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path)
    inputs = resolve_evidence_inputs(md)
    assert inputs.markdown == md
    assert inputs.json_report.name.endswith(".json")
    assert inputs.sarif is not None and inputs.sarif.name.endswith(".sarif.json")
    assert inputs.sbom is not None and inputs.sbom.name == "sbom.cdx.json"


def test_build_evidence_pack_zip_membership_and_order(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path)
    dest = tmp_path / "packs"
    zip_path = build_evidence_pack(md, dest, when_stamp="20261009T120000Z")
    assert zip_path.name.startswith("repolens-evidence-")
    assert zip_path.suffix == ".zip"
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
    # Deterministic order; PDF may be absent → NOTES.txt instead
    assert names[0] == "audit.md"
    assert "findings.json" in names
    assert "findings.sarif.json" in names
    assert "sbom.cdx.json" in names
    assert "provenance.json" in names
    assert names.index("findings.json") < names.index("findings.sarif.json")
    assert names.index("findings.sarif.json") < names.index("sbom.cdx.json")
    assert names.index("sbom.cdx.json") < names.index("provenance.json")
    # No unexpected members beyond known set
    allowed = set(EVIDENCE_MEMBERS) | {"NOTES.txt", "audit.pdf"}
    assert set(names) <= allowed


def test_build_evidence_pack_provenance_contents(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path)
    zip_path = build_evidence_pack(md, tmp_path / "out", when_stamp="20261009T120000Z")
    with zipfile.ZipFile(zip_path) as zf:
        prov = json.loads(zf.read("provenance.json"))
    assert prov["gitSha"] == "abc123"
    assert prov["provider"] == "openai"
    assert prov["model"] == "gpt-4.1-mini"
    assert prov["scannerDigests"]["gitleaks"] == "deadbeef"
    assert prov["promptTemplateHash"] == "tmplhash"
    assert prov["journalTipHash"] == "tiphash"
    assert "pandocPdf" in prov  # bool: whether PDF was included


def test_build_evidence_pack_without_sbom_omits_member(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path, with_sbom=False)
    zip_path = build_evidence_pack(md, tmp_path / "out", when_stamp="t")
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
    assert "sbom.cdx.json" not in names
    assert "NOTES.txt" in names  # records skipped optional artifacts


def test_evidence_pack_includes_executive_summary_md(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path, with_sbom=False)
    zip_path = build_evidence_pack(
        md, tmp_path / "out", when_stamp="t", try_pdf=False, summary_format="md"
    )
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        text = zf.read("executive_summary.md").decode("utf-8")
    assert "executive_summary.md" in names
    assert "findings.json" in names
    assert "audit.pdf" not in names
    assert "# RepoLens executive summary" in text


def test_evidence_pack_includes_executive_summary_html(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path, with_sbom=False)
    zip_path = build_evidence_pack(
        md, tmp_path / "out", when_stamp="t", try_pdf=False, summary_format="html"
    )
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
    assert "executive_summary.html" in names
    assert "executive_summary.md" not in names
    assert "findings.json" in names


def test_cli_export_pack_with_executive_summary(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path, with_sbom=False)
    dest = tmp_path / "packs"
    result = runner.invoke(
        app,
        [
            "export", str(md),
            "--evidence-pack", "--executive-summary",
            "--format", "md",
            "--out", str(dest),
        ],
    )
    assert result.exit_code == 0, result.output
    zips = list(dest.glob("repolens-evidence-*.zip"))
    assert len(zips) == 1
    with zipfile.ZipFile(zips[0]) as zf:
        names = zf.namelist()
    assert "executive_summary.md" in names
    assert "findings.json" in names


def test_cli_export_evidence_pack(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path)
    result = runner.invoke(
        app,
        ["export", str(md), "--evidence-pack", "--out", str(tmp_path / "packs")],
    )
    assert result.exit_code == 0, result.output
    zips = list((tmp_path / "packs").glob("repolens-evidence-*.zip"))
    assert len(zips) == 1


def test_resolve_rejects_missing_json(tmp_path: Path) -> None:
    md = tmp_path / "alone.md"
    md.write_text("# x\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="json"):
        resolve_evidence_inputs(md)


def _listed(category: str, file: str, title: str, *, high: bool = False, **extra: object) -> Issue:
    if high:
        return Issue(
            severity=Severity.HIGH,
            priority="P1",
            category=category,
            file=file,
            line=1,
            title=title,
            explanation="e",
            impact="known",
            recommendedFix="r",
            codeExample="# x\n",
            **extra,
        )
    return Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category=category,
        file=file,
        line=1,
        title=title,
        explanation="e",
        recommendedFix="r",
        **extra,
    )


def test_due_diligence_lists_facts_and_names_a_missing_list(tmp_path: Path) -> None:
    facts = _write_report_bundle(
        tmp_path / "facts",
        issues=[
            _listed("gitleaks", "src/app.py", "AWS key"),
            _listed(
                "osv",
                "uv.lock",
                "CVE-2024-1234 in pkg",
                high=True,
                advisoryId="CVE-2024-1234",
            ),
            _listed("checkov", "main.tf", "CKV_AWS_1 bucket"),
            _listed("arch.import_cycle", "src/a.py", "Import cycle a, b", high=True),
        ],
        licenses=["MIT"],
    )
    packed = build_evidence_pack(
        facts, tmp_path / "facts-out", when_stamp="20261009T120000Z", due_diligence=True
    )
    assert packed.name.startswith("repolens-due-diligence-")
    with zipfile.ZipFile(packed) as zf:
        names = zf.namelist()
        secrets = zf.read("secrets.txt").decode("utf-8")
        cves = zf.read("cves.txt").decode("utf-8")
        iac = zf.read("iac.txt").decode("utf-8")
        cycles = zf.read("cycles.txt").decode("utf-8")
    assert "audit.md" in names
    assert "findings.json" in names
    assert "src/app.py:1 AWS key" in secrets
    assert "uv.lock:1 CVE-2024-1234 in pkg" in cves
    assert "main.tf:1 CKV_AWS_1 bucket" in iac
    assert "src/a.py:1 Import cycle a, b" in cycles
    for text in (secrets, cves, iac, cycles):
        assert "MIT" not in text
        assert "CVE-2099-0001" not in text

    empty = _write_report_bundle(tmp_path / "empty", with_sbom=False, licenses=["MIT"])
    missing = build_evidence_pack(
        empty, tmp_path / "empty-out", when_stamp="20261009T120100Z", due_diligence=True
    )
    with zipfile.ZipFile(missing) as zf:
        absent = zf.read("secrets.txt").decode("utf-8")
        assert "sbom.cdx.json" not in zf.namelist()
    assert absent == "This review did not record this list.\n"
    assert "MIT" not in absent


def test_due_diligence_cycle_count_uses_the_graph(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path, graph=GraphBlock(status="ok", cycleCount=0))
    packed = build_evidence_pack(
        md, tmp_path / "out", when_stamp="20261009T120200Z", due_diligence=True
    )
    with zipfile.ZipFile(packed) as zf:
        text = zf.read("cycles.txt").decode("utf-8")
    assert text == "This review recorded 0 import cycles.\n"


def test_evidence_pack_omits_the_due_diligence_lists(tmp_path: Path) -> None:
    md = _write_report_bundle(tmp_path)
    packed = build_evidence_pack(md, tmp_path / "packs", when_stamp="20261009T120000Z")
    with zipfile.ZipFile(packed) as zf:
        names = zf.namelist()
    assert "secrets.txt" not in names
    assert packed.name.startswith("repolens-evidence-")


def test_export_help_names_due_diligence() -> None:
    result = runner.invoke(app, ["export", "--help"])
    assert result.exit_code == 0
    assert "--due-diligence" in result.output

