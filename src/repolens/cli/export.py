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
    bits = [f"Reviewed: {path.name}"]
    place = source_value(prov)
    if place:
        bits.append(place)
    return " · ".join(bits)


_AREA_CONFIDENCE = {
    "Security": "securityAuditConfidence",
    "Reliability": "reliabilityAuditConfidence",
    "Architecture": "architectureAuditConfidence",
}


def _count_bit(count: int, singular: str, plural: str) -> str:
    noun = singular if count == 1 else plural
    return f"{count} {noun}"


def _gate_line(report: FindingReport) -> str:
    if report.issues:
        findings = sum(1 for issue in report.issues if issue.source != "llm")
        notes = len(report.issues) - findings
    else:
        summary = report.summary
        findings = summary.critical + summary.high + summary.medium + summary.low
        notes = 0
    blockers = report.summary.critical + report.summary.high
    if blockers:
        head = f"Failed — {_count_bit(blockers, 'blocker', 'blockers')}"
    else:
        head = "Passed — 0 blockers"
    return f"{head} (scanners + Fast Brain: {findings}; AI suggestions: {notes})"


def _work_line(row, report: FindingReport) -> str:
    field = _AREA_CONFIDENCE.get(row.area)
    value = getattr(report, field) if field else None
    total = row.answered + row.open_count
    score = f"{row.answered}/{total} checks done" if total else f"{value}% audit score"
    score = "not run" if value is None else score
    notes = _count_bit(row.notes, "AI suggestion", "AI suggestions")
    return f"{score} · {row.confirmed} confirmed · {notes} · {row.open_count} unanswered"


def _add_work_rows(table: Table, report: FindingReport) -> None:
    from repolens.report_brief import review_brief

    brief = review_brief(report)
    table.add_row("Release gate", _gate_line(report))
    for row in brief.for_product:
        table.add_row(f"{row.area} audit", _work_line(row, report))


_SECONDS_PER_MINUTE = 60
_SECONDS_PER_HOUR = 3600
_SCOPE_KIND_SHOWN = 3
_NAMED_SKIP_LIMIT = 2


def _short_duration(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    if seconds < _SECONDS_PER_MINUTE:
        if seconds == int(seconds):
            return f"{int(seconds)}s"
        return f"{seconds:.1f}s"
    total = int(seconds + 0.5)
    hours, rem = divmod(total, _SECONDS_PER_HOUR)
    minutes, secs = divmod(rem, _SECONDS_PER_MINUTE)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    return f"{minutes}m {secs}s"


def _coverage_line(report: FindingReport) -> str | None:
    from repolens.report import checklist_completeness

    bits: list[str] = []
    completeness = checklist_completeness(report)
    coverage = report.coverage
    if completeness is not None and coverage is not None:
        done = len(coverage.covered) + len(coverage.na)
        total = done + len(coverage.missed)
        bits.append(f"{done}/{total} ({completeness}%) questions closed")
    if report.scannerRuns:
        ran = sum(1 for row in report.scannerRuns if row.status == "ran")
        bits.append(f"{ran}/{len(report.scannerRuns)} scanners ran")
    if not bits:
        return None
    return " · ".join(bits)


def _ai_pack_bit(report: FindingReport, scanned: int, packed: int) -> str:
    prov = report.provenance
    bypassed = report.llmBypassed or (prov is not None and prov.llmBypassed)
    if packed == 0 or bypassed:
        if prov is not None and prov.triageRouting:
            return "AI skipped (triage clean)"
        return "AI skipped"
    if report.changeSet is not None:
        return f"{packed:,} changed/related read by AI"
    if packed < scanned:
        return f"{packed:,} highest-priority read by AI"
    return f"{packed:,} also read by AI"


def _scope_line(report: FindingReport, files: int) -> str:
    prov = report.provenance
    scanned = files
    if prov is not None and prov.fastBrainFiles is not None:
        scanned = prov.fastBrainFiles
    packed = prov.llmPackFiles if prov is not None else None
    kinds = list(prov.scannedKinds) if prov is not None else []
    shown = kinds[:_SCOPE_KIND_SHOWN]
    kind_bit = ""
    if shown:
        extra = "…" if len(kinds) > _SCOPE_KIND_SHOWN else ""
        kind_bit = f" ({', '.join(shown)}{extra})"
    line = f"{scanned:,} files{kind_bit}"
    if packed is not None:
        line = f"{line} · {_ai_pack_bit(report, scanned, packed)}"
    skips = list(prov.skipPaths) if prov is not None else []
    if 1 <= len(skips) <= _NAMED_SKIP_LIMIT:
        line = f"{line} · skip: {', '.join(skips)}"
    elif len(skips) > _NAMED_SKIP_LIMIT:
        line = f"{line} · {len(skips)} skip rules"
    return line


def _duration_line(report: FindingReport) -> str | None:
    clock = _short_duration(report.durationSeconds)
    extras: list[str] = []
    prov = report.provenance
    if prov is not None and prov.fastBrainSeconds is not None:
        brain = _short_duration(prov.fastBrainSeconds)
        if brain is not None:
            extras.append(f"Fast Brain {brain}")
    timed = [
        run.durationSeconds
        for run in report.scannerRuns
        if run.durationSeconds is not None
    ]
    if timed:
        scanners = _short_duration(sum(timed))
        if scanners is not None:
            extras.append(f"Scanners {scanners}")
    if clock is None and not extras:
        return None
    if clock is None:
        return " · ".join(extras)
    if extras:
        return f"{clock} ({' · '.join(extras)})"
    return clock


def _add_run_rows(table: Table, report: FindingReport, files: int) -> None:
    coverage = _coverage_line(report)
    if coverage is not None:
        table.add_row("Checklist & tools", coverage)
    table.add_row("Scope", _scope_line(report, files))
    duration = _duration_line(report)
    if duration is not None:
        table.add_row("Duration", duration)


def _print_close(report: FindingReport) -> None:
    console.print(
        "Checks done = review questions answered, not code quality. "
        "AI suggestions and unanswered checks do not fail the gate."
    )
    console.print("Review incomplete.") if report.auditIncomplete else None
    label = llm_status_label(report)
    if label is not None:
        console.print(f"Model: {label}")
    from repolens.report import format_collapsed_duplicates

    collapsed = format_collapsed_duplicates(report)
    if collapsed is not None:
        console.print(f"Same issue, counted once: {collapsed}")
    if report.suppressedIssues:
        from repolens.report_metrics import suppression_suffix

        console.print(
            f"Suppressed: {len(report.suppressedIssues)}{suppression_suffix(report)}"
        )


def _print_summary(confidence: int, files: int, report: FindingReport, *, dry_run: bool) -> None:
    del confidence
    banner = _reviewed_banner(report.provenance)
    if banner:
        console.print(banner)
    console.print(f"Dry run. Files: {files}.") if dry_run else None
    table = Table(title="Summary")
    table.add_column("Metric")
    table.add_column("Value", overflow="fold")
    _add_work_rows(table, report)
    _add_run_rows(table, report, files)
    console.print(table)
    _print_close(report)
