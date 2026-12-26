"""``repolens setup`` writes the project skip list."""

from __future__ import annotations

from pathlib import Path

import typer

from repolens.cli.app import _coerce_local_path, app, console
from repolens.cli.exit_codes import EXIT_BAD_INPUT
from repolens.project_setup import context_file_lines, setup_project
from repolens.sources import SourceError


@app.command("setup")
def setup_cmd(
    path: str | None = typer.Option(None, "--path", help="Project root (default: .)"),
) -> None:
    """Write skip paths. Also report missing product, design, and threat-model files."""
    try:
        local = _coerce_local_path(path) or Path(".")
    except SourceError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT) from None
    root = local.resolve()
    if not root.is_dir():
        console.print(f"[red]Path is not a directory: {root}[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    try:
        written = setup_project(root)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT) from None
    console.print(f"Wrote {written}")
    for line in context_file_lines(root):
        console.print(line)
