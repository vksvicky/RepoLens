"""Write the packaged RepoLens | audited pill. No network."""

from __future__ import annotations

import importlib.resources
from pathlib import Path

import typer

from repolens.cli.app import app
from repolens.cli.exit_codes import EXIT_BAD_INPUT

_EXTERNAL = ("href=\"http", "href='http", "xlink:href=\"http", "xlink:href='http")


@app.command("badge")
def badge_cmd(
    out: Path = typer.Option(
        Path("repolens-badge.svg"),
        "--out",
        help="Where to write the pill",
    ),
) -> None:
    """Write the offline RepoLens | audited pill. No network."""
    template = (
        importlib.resources.files("repolens")
        .joinpath("repolens-badge.svg")
        .read_text(encoding="utf-8")
    )
    lowered = template.lower()
    if "<script" in lowered or any(token in lowered for token in _EXTERNAL):
        typer.echo("The packaged badge is not safe to write.", err=True)
        raise typer.Exit(code=EXIT_BAD_INPUT)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(template, encoding="utf-8")
    typer.echo(out)
