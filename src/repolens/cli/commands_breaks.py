"""``repolens breaks`` — callers, missing companions, and tests for a change-set."""

from __future__ import annotations

from pathlib import Path

import typer

from repolens.changeset import list_git_changed_paths
from repolens.cli.app import app
from repolens.cli.exit_codes import EXIT_BAD_INPUT, EXIT_NOT_READY
from repolens.git_churn import GitChurnError, is_safe_since
from repolens.git_refs import git_available, is_safe_git_ref, resolve_diff_base
from repolens.what_breaks import format_what_breaks, what_breaks


@app.command("breaks")
def breaks_cmd(
    path: Path = typer.Option(Path("."), "--path", help="Repository root"),
    git_diff: str = typer.Option("auto", "--git-diff", help="Change-set base, or auto"),
    since: str = typer.Option("6.months", "--since", help="git log --since (allowlisted)"),
    fmt: str = typer.Option("", "--format", help="json for the machine-readable object"),
) -> None:
    """Show what a change-set reaches. No scanners and no model."""
    chosen = fmt.strip().lower()
    if chosen not in {"", "json"}:
        typer.echo("Format must be json or omitted.")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    window = since.strip()
    if not is_safe_since(window):
        typer.echo(f"unsafe since: {window!r}")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    root = path.resolve()
    if not git_available(root):
        typer.echo("not a git repository")
        raise typer.Exit(code=EXIT_NOT_READY)
    changed = _change_set(root, git_diff)
    try:
        result = what_breaks(root, changed, since=window, history_required=True)
    except GitChurnError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=EXIT_NOT_READY) from exc
    typer.echo(format_what_breaks(result, as_json=chosen == "json"))


def _change_set(root: Path, git_diff: str) -> list[str]:
    raw = git_diff.strip()
    base = None if raw.lower() in {"", "auto"} else raw
    if base is not None and not is_safe_git_ref(base):
        typer.echo(f"unsafe git ref: {base!r}")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    resolved = resolve_diff_base(cli_base=base, cwd=root)
    return list_git_changed_paths(root, resolved, include_dirty=True)
