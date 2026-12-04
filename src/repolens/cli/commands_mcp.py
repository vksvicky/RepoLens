"""``repolens mcp config`` — print the MCP server entry, or write it with --write."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from repolens.cli.app import app
from repolens.cli.exit_codes import EXIT_BAD_INPUT, JSON_INDENT
from repolens.mcp.config import mcp_server_config, write_mcp_config

mcp_app = typer.Typer(
    name="mcp",
    help="MCP server config. Printing does not change an editor file.",
    no_args_is_help=True,
)
app.add_typer(mcp_app, name="mcp")


@mcp_app.command("config")
def config_cmd(
    path: Path = typer.Option(Path("."), "--path", help="Repository the server should open"),
    write: str = typer.Option(
        "",
        "--write",
        help="cursor, claude, or both. Omit this flag to print the JSON only.",
    ),
) -> None:
    """Print the RepoLens MCP config. Write an editor file only with --write."""
    root = path.expanduser().resolve()
    if not root.is_dir():
        typer.echo(f"Not a directory: {root}")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    if write.strip():
        try:
            write_mcp_config(root, write)
        except ValueError as exc:
            typer.echo(str(exc))
            raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    typer.echo(json.dumps(mcp_server_config(root), indent=JSON_INDENT))
