"""Report export and summary table helpers."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import typer
from rich.table import Table

from repolens.bitbucket_insights import write_bitbucket_insights
from repolens.cli.app import app, console
from repolens.cli.exit_codes import EXIT_BAD_INPUT
from repolens.evidence_pack import (
    build_due_diligence_pack,
    build_evidence_pack,
    resolve_evidence_inputs,
)
from repolens.executive_summary import write_executive_summary
from repolens.gitlab_codequality import write_gitlab_codequality
from repolens.report_html import collect_explanations, write_full_report_html
from repolens.schema import FindingReport


@app.command()
def export(
    report: Path = typer.Argument(
        ...,
        exists=True,
        readable=True,
        help="Markdown/JSON report path, or a reports directory (with --evidence-pack)",
    ),
    pdf: bool = typer.Option(False, "--pdf", help="Convert with pandoc if available"),
    evidence_pack: bool = typer.Option(
        False,
        "--evidence-pack",
        help="Write a timestamped M&A zip (Markdown, JSON, SARIF, SBOM, provenance)",
    ),
    due_diligence: bool = typer.Option(
        False,
        "--due-diligence",
        help=(
            "Evidence-pack members plus secret, CVE, IaC, and cycle lists. "
            "A missing list is named. Not a rename of --evidence-pack."
        ),
    ),
    executive_summary: bool = typer.Option(
        False,
        "--executive-summary",
        help="Write a 2-page board summary (Markdown; use --format html for HTML)",
    ),
    fmt: str = typer.Option(
        "md",
        "--format",
        help="md | html for --executive-summary (default md)",
    ),
    out: Path | None = typer.Option(
        None,
        "--out",
        help="Output directory for pack/summary (default: next to the report)",
    ),
    gitlab_codequality: Path | None = typer.Option(
        None,
        "--gitlab-codequality",
        help="Write GitLab code-quality JSON for this FindingReport",
    ),
    bitbucket_insights: Path | None = typer.Option(
        None,
        "--bitbucket-insights",
        help="Write Bitbucket Code Insights JSON for this FindingReport",
    ),
    report_html: Path | None = typer.Option(
        None,
        "--report-html",
        help="Write the full gate report as one self-contained HTML file",
    ),
    explain_issues: bool = typer.Option(
        False, "--explain", help="Add each issue's stored explanation to the HTML page"
    ),
) -> None:
    """Export or convert an existing report."""
    _run_export(
        _ExportJob(
            report, pdf, evidence_pack, due_diligence, executive_summary, fmt, out,
            gitlab_codequality, bitbucket_insights, report_html, explain_issues,
        )
    )


@dataclass(frozen=True)
class _ExportJob:
    report: Path
    pdf: bool
    evidence_pack: bool
    due_diligence: bool
    executive_summary: bool
    fmt: str
    out: Path | None
    gitlab_codequality: Path | None
    bitbucket_insights: Path | None
    report_html: Path | None
    explain_issues: bool


def _reject_combined_export(job: _ExportJob) -> None:
    host_exports = [
        flag for flag in (job.gitlab_codequality, job.bitbucket_insights) if flag is not None
    ]
    pack_or_board = (
        job.evidence_pack or job.due_diligence or job.executive_summary or job.pdf
    )
    both_packs = job.evidence_pack and job.due_diligence
    html_clash = job.report_html is not None and (host_exports or pack_or_board)
    host_clash = len(host_exports) > 1 or (host_exports and pack_or_board)
    if html_clash or host_clash or both_packs:
        console.print("[red]That export cannot be combined with another export[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)


def _run_export(job: _ExportJob) -> None:
    report = job.report
    pdf = job.pdf
    evidence_pack = job.evidence_pack
    due_diligence = job.due_diligence
    executive_summary = job.executive_summary
    fmt = job.fmt
    out = job.out
    gitlab_codequality = job.gitlab_codequality
    bitbucket_insights = job.bitbucket_insights
    report_html = job.report_html
    explain_issues = job.explain_issues
    _reject_combined_export(job)
    if bitbucket_insights is not None:
        _write_host_export(
            report, bitbucket_insights, write_bitbucket_insights, "Bitbucket Insights"
        )
        return
    if gitlab_codequality is not None:
        _write_host_export(
            report, gitlab_codequality, write_gitlab_codequality, "GitLab code quality"
        )
        return
    explain_mode = "each" if explain_issues else None
    _require_html_for_explain(explain_mode, report_html)
    if report_html is not None:
        _write_report_html(report, report_html, explain_mode=explain_mode)
        return
    dest = out or (report.resolve() if report.is_dir() else report.resolve().parent)
    if due_diligence:
        summary_format = fmt if executive_summary else None
        _write_due_diligence(report, dest, summary_format=summary_format)
        return
    if evidence_pack:
        summary_format = fmt if executive_summary else None
        _write_evidence_pack(report, dest, summary_format=summary_format)
        return
    if executive_summary:
        path = _write_board_summary(report, dest, fmt)
        if pdf:
            _pandoc_pdf(path)
        return
    if not pdf:
        typer.echo(f"Report: {report.resolve()}")
        return
    _pandoc_pdf(report)


def _require_html_for_explain(mode: str | None, report_html: Path | None) -> None:
    if mode == "each" and report_html is None:
        console.print("[red]--explain needs --report-html[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)


def _write_report_html(
    report: Path, dest: Path, *, explain_mode: str | None = None
) -> None:
    try:
        inputs = resolve_evidence_inputs(report)
        written = inputs.markdown.read_text(encoding="utf-8")
        notes = None
        if explain_mode == "each":
            root = None
            prov = inputs.report.provenance
            if prov is not None and prov.reviewedPath:
                root = Path(prov.reviewedPath)
            notes = collect_explanations(inputs.report, root=root)
        path = write_full_report_html(
            inputs.report, dest, markdown=written, explanations=notes
        )
    except (OSError, FileNotFoundError, ValueError) as exc:
        console.print(f"[red]report html failed:[/red] {exc}")
        raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    console.print(f"[green]HTML report:[/green] {path}")


def _write_evidence_pack(
    report: Path, dest: Path, *, summary_format: str | None = None
) -> None:
    _write_pack(
        report,
        dest,
        build_evidence_pack,
        summary_format=summary_format,
        label="Evidence pack",
    )


def _write_due_diligence(
    report: Path, dest: Path, *, summary_format: str | None = None
) -> None:
    _write_pack(
        report,
        dest,
        build_due_diligence_pack,
        summary_format=summary_format,
        label="Due diligence",
    )


def _write_pack(
    report: Path,
    dest: Path,
    builder,
    *,
    summary_format: str | None,
    label: str,
) -> None:
    try:
        zip_path = builder(report, dest, summary_format=summary_format)
    except (OSError, FileNotFoundError, ValueError) as exc:
        console.print(f"[red]{label} failed:[/red] {exc}")
        raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    console.print(f"[green]{label}:[/green] {zip_path}")


def _write_board_summary(report: Path, dest: Path, fmt: str) -> Path:
    fmt_norm = fmt.strip().lower()
    if fmt_norm not in {"md", "html"}:
        console.print("[red]--format must be md or html[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    try:
        inputs = resolve_evidence_inputs(report)
        path = write_executive_summary(inputs.report, dest, fmt=fmt_norm)
    except (OSError, FileNotFoundError, ValueError) as exc:
        console.print(f"[red]executive summary failed:[/red] {exc}")
        raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    console.print(f"[green]Executive summary:[/green] {path}")
    return path


def _write_host_export(report: Path, dest: Path, writer, label: str) -> None:
    if report.suffix.lower() != ".json" or report.name.endswith(".sarif.json"):
        console.print(f"[red]{label} needs a FindingReport JSON file[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    try:
        loaded = FindingReport.model_validate_json(report.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        console.print(f"[red]{label} failed:[/red] {exc}")
        raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    path = writer(loaded, dest)
    console.print(f"[green]{label}:[/green] {path}")


def _pandoc_pdf(report: Path) -> None:
    pandoc = shutil.which("pandoc")
    if not pandoc:
        console.print(
            "[yellow]pandoc not found.[/yellow] Install pandoc or use Print → Save as PDF."
        )
        raise typer.Exit(code=EXIT_BAD_INPUT)
    pdf_out = report.with_suffix(".pdf")
    completed = subprocess.run([pandoc, str(report), "-o", str(pdf_out)], check=False)
    if completed.returncode != 0:
        console.print("[red]pandoc failed[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    console.print(f"[green]PDF:[/green] {pdf_out}")


def llm_status_label(report: FindingReport) -> str | None:
    """Short LLM row for the CLI summary table (Phase 6.3 triage-aware)."""
    if report.llmReusedFrom:
        return f"reused from {report.llmReusedFrom}"
    if report.llmBypassed:
        return "bypassed (scanners clean at triage floor)"
    if report.llmSkipped:
        return "skipped (no file delta; no prior snapshot)"
    return None


def _reviewed_banner(prov) -> str | None:
    if prov is None or not prov.reviewedPath:
        return None
    from repolens.provenance_attest import source_value

    path = Path(prov.reviewedPath)
    bits = [f"Reviewed: {path.name}", str(path)]
    place = source_value(prov)
    if place:
        bits.append(place)
    return " · ".join(bits)


_AREA_CONFIDENCE = {
    "Security": "securityAuditConfidence",
    "Reliability": "reliabilityAuditConfidence",
    "Architecture": "architectureAuditConfidence",
}


def _work_line(row, report: FindingReport) -> str:
    from repolens.report_brief import _count_phrase
    from repolens.report_metrics import open_question_count_clause

    confirmed = _count_phrase(row.confirmed, "confirmed item", "confirmed items")
    notes = _count_phrase(row.notes, "review note", "review notes")
    field = _AREA_CONFIDENCE.get(row.area)
    value = getattr(report, field) if field else None
    score = "not run" if value is None else f"{value}%"
    clause = open_question_count_clause(report, row.area)
    head = f"{score} — {clause}" if clause else score
    return f"{head}. {confirmed}, {notes}. {row.action}"


def _add_work_rows(table: Table, report: FindingReport) -> str:
    from repolens.report_brief import issue_answer, release_impact, review_brief

    brief = review_brief(report)
    table.add_row("Issues", issue_answer(report))
    table.add_row("For everyone", brief.for_everyone)
    if brief.confirmed_unlisted:
        table.add_row("To fix", brief.confirmed_unlisted)
        return "counts"
    for row in brief.for_product:
        table.add_row(row.area, _work_line(row, report))
    for label, value in release_impact(report):
        table.add_row(label, value)
    return "areas"


def _add_place_rows(table: Table, prov) -> None:
    if prov is None or not prov.reviewedPath:
        return
    from repolens.provenance_attest import source_value

    path = Path(prov.reviewedPath)
    table.add_row("Project", path.name)
    table.add_row("Path", str(path))
    place = source_value(prov)
    if place:
        table.add_row("Source", place)


def _add_audit_rows(table: Table, report: FindingReport, confidence: int, areas: str) -> None:
    table.add_row("Gate confidence", f"{confidence}%")
    if areas == "areas":
        return
    audits = (
        ("Security audit", report.securityAuditConfidence),
        ("Reliability audit", report.reliabilityAuditConfidence),
        ("Architecture audit", report.architectureAuditConfidence),
    )
    for label, value in audits:
        table.add_row(label, "not run" if value is None else f"{value}%")


def _add_run_rows(table: Table, report: FindingReport) -> None:
    from repolens.report import format_duration

    prov = report.provenance
    scanned = prov.fastBrainFiles if prov is not None else None
    packed = prov.llmPackFiles if prov is not None else None
    if scanned is not None:
        table.add_row("Files scanned", str(scanned))
    if packed is not None:
        table.add_row("LLM pack files", str(packed))
    duration = format_duration(report.durationSeconds)
    if duration is not None:
        table.add_row("Duration", duration)
    from repolens.pipeline.pass_timing import activity_time_rows

    for label, value in activity_time_rows(report):
        table.add_row(label, value)
    if report.scannerRuns:
        ran = sum(1 for row in report.scannerRuns if row.status == "ran")
        table.add_row("Scanners ran", f"{ran}/{len(report.scannerRuns)}")
        from repolens.report_blocks import format_scanner_times

        times = format_scanner_times(report.scannerRuns)
        if times:
            table.add_row("Scanner time", times.removeprefix("Scanners: "))


def _review_completeness_line(report: FindingReport, confidence: int) -> str:
    from repolens.report import checklist_completeness

    completeness = checklist_completeness(report)
    coverage = report.coverage
    if completeness is None or coverage is None:
        return f"Review completeness {confidence}%."
    done = len(coverage.covered) + len(coverage.na)
    total = done + len(coverage.missed)
    return f"Review completeness {done}/{total} ({completeness}%)."


def _print_close(report: FindingReport, confidence: int) -> None:
    from repolens.report import GATE_CONFIDENCE_TABLE_NOTE, format_duration
    from repolens.report_brief import review_brief

    brief = review_brief(report)
    duration = format_duration(report.durationSeconds)
    clock = f" {duration}." if duration else ""
    console.print(
        f"Release gate {brief.release_gate.lower()}.{clock} "
        f"{_review_completeness_line(report, confidence)}"
    )
    console.print(GATE_CONFIDENCE_TABLE_NOTE)
    console.print("Review incomplete.") if report.auditIncomplete else None
    label = llm_status_label(report)
    if label is not None:
        console.print(f"Model: {label}")


def _print_extra_lines(report: FindingReport) -> None:
    from repolens.metrics import low_audit_brief
    from repolens.report import format_collapsed_duplicates

    collapsed = format_collapsed_duplicates(report)
    if collapsed is not None:
        console.print(f"Same issue, counted once: {collapsed}")
    if report.suppressedIssues:
        from repolens.report_metrics import suppression_suffix

        console.print(
            f"Suppressed: {len(report.suppressedIssues)}{suppression_suffix(report)}"
        )
    for reason in list(report.scoreNotes) or low_audit_brief(report):
        console.print(reason)
    cov = report.coverage
    missed = cov.missed if cov is not None else []
    if missed:
        noun = "question" if len(missed) == 1 else "questions"
        verb = "was" if len(missed) == 1 else "were"
        console.print(
            f"{len(missed)} checklist {noun} {verb} not finished. "
            "Each one is explained under Review questions in the report."
        )


def _print_summary(confidence: int, files: int, report: FindingReport, *, dry_run: bool) -> None:
    banner = _reviewed_banner(report.provenance)
    if banner:
        console.print(banner)
    console.print(f"Dry run. Files: {files}.") if dry_run else None
    table = Table(title="Summary")
    table.add_column("Metric")
    table.add_column("Value", overflow="fold")
    areas = _add_work_rows(table, report)
    _add_place_rows(table, report.provenance)
    _add_audit_rows(table, report, confidence, areas)
    _add_run_rows(table, report)
    console.print(table)
    _print_close(report, confidence)
    _print_extra_lines(report)
