"""``repolens verify <stableId>`` re-checks one Fast Brain finding."""

from __future__ import annotations

from pathlib import Path

import typer

from repolens.cli.app import _coerce_local_path, app, console
from repolens.cli.exit_codes import EXIT_BAD_INPUT
from repolens.explain import IssueNotFoundError, find_issue, load_latest_report
from repolens.sources import SourceError
from repolens.verify_one import verify_one


@app.command("verify")
def verify_cmd(
    uuid: str = typer.Argument(..., help="Fingerprint (stableId) from a gate report"),
    path: str | None = typer.Option(None, "--path", help="Project root (default: .)"),
    out: Path | None = typer.Option(
        None, "--out", help="Report directory containing gate JSON"
    ),
) -> None:
    """Re-check one confirmed Fast Brain finding. No model and no scanner."""
    try:
        local = _coerce_local_path(path) or Path(".")
    except SourceError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT) from None
    root = local.resolve()
    try:
        report, _json_path = load_latest_report(root, out_dir=out)
        issue = find_issue(report, uuid)
    except (IssueNotFoundError, FileNotFoundError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    verdict = verify_one(root, issue)
    if verdict.status == "still_present":
        console.print(verdict.detail)
        raise typer.Exit(code=1)
    if verdict.status == "refused":
        console.print(f"[red]{verdict.detail}[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    console.print(verdict.detail)
