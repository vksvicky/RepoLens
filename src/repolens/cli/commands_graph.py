"""``repolens graph`` — query the Python import graph (C2)."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from repolens.architecture.fas import (
    candidate_feedback_arc_sets,
    metrics_without_edges,
    parse_omit_edge_token,
)
from repolens.cli.app import app, console
from repolens.cli.exit_codes import EXIT_BAD_INPUT, EXIT_NOT_READY, JSON_INDENT
from repolens.config import load_config
from repolens.graph import analyse_repo_graph
from repolens.graph.map import build_graph_map
from repolens.graph.query import (
    direct_dependencies,
    direct_dependents,
    would_create_cycle,
)
from repolens.graph.types import GraphStatus

graph_app = typer.Typer(
    name="graph",
    help="Python import-graph queries (no LLM).",
    no_args_is_help=True,
)
app.add_typer(graph_app, name="graph")


def _graph(root: Path):
    cfg = load_config(root)
    result = analyse_repo_graph(root, config=cfg.graph)
    if result.status == GraphStatus.FAILED:
        console.print("[red]Graph analysis not OK[/red]")
        for gap in result.durability_gaps:
            console.print(f"  {gap}")
        raise typer.Exit(code=EXIT_NOT_READY)
    return result


def _emit_json(rows: object) -> None:
    typer.echo(json.dumps(rows, indent=JSON_INDENT))


def _emit_text(rows: object) -> None:
    if isinstance(rows, list):
        if not rows:
            console.print("(none)")
            return
        for row in rows:
            console.print(row if isinstance(row, str) else json.dumps(row))
        return
    typer.echo(json.dumps(rows, indent=JSON_INDENT))


def _emit(rows: object, *, as_json: bool) -> None:
    _emit_json(rows) if as_json else _emit_text(rows)


@graph_app.command("deps")
def graph_deps(
    module: str = typer.Argument(..., help="Importer module, e.g. packcycle.a"),
    path: Path = typer.Option(Path("."), "--path"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Direct imports of MODULE."""
    _emit(direct_dependencies(_graph(path.resolve()), module), as_json=as_json)


@graph_app.command("dependents")
def graph_dependents(
    module: str = typer.Argument(..., help="Imported module"),
    path: Path = typer.Option(Path("."), "--path"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Modules that import MODULE."""
    _emit(direct_dependents(_graph(path.resolve()), module), as_json=as_json)


@graph_app.command("cycles")
def graph_cycles(
    path: Path = typer.Option(Path("."), "--path"),
    fmt: str = typer.Option("json", "--format", help="json"),
) -> None:
    """Cycle groups plus cyclicity. JSON on stdout."""
    if fmt.strip().lower() != "json":
        console.print("[red]--format must be json[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    result = _graph(path.resolve())
    cycles_out = []
    for c in result.cycles:
        scc = set(c.modules)
        edges = [
            {
                "importer": e.importer,
                "imported": e.imported,
                "line": e.line,
                "kind": str(e.kind),
            }
            for e in result.gated_edges
            if e.importer in scc and e.imported in scc
        ]
        cycles_out.append({"modules": list(c.modules), "edges": edges})
    payload = {
        "cyclicity": result.cyclicity,
        "cycleCount": len(result.cycles),
        "cycles": cycles_out,
    }
    typer.echo(json.dumps(payload, indent=JSON_INDENT))


@graph_app.command("edges")
def graph_edges(
    path: Path = typer.Option(Path("."), "--path"),
    fmt: str = typer.Option("json", "--format", help="json"),
) -> None:
    """Gated import edges (importer, imported, kind, line). JSON on stdout."""
    if fmt.strip().lower() != "json":
        console.print("[red]--format must be json[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    result = _graph(path.resolve())
    rows = [
        {
            "importer": e.importer,
            "imported": e.imported,
            "kind": str(e.kind),
            "line": e.line,
        }
        for e in result.gated_edges
    ]
    typer.echo(json.dumps(rows, indent=JSON_INDENT))


@graph_app.command("breakup")
def graph_breakup(
    path: Path = typer.Option(Path("."), "--path"),
    fmt: str = typer.Option("json", "--format", help="json"),
    omit_edge: list[str] | None = typer.Option(
        None,
        "--omit-edge",
        help="Preview without this import (importer:imported). Repeatable. Does not edit files.",
    ),
) -> None:
    """Candidate cycle cuts, or cyclicity after omitting edges. JSON on stdout."""
    if fmt.strip().lower() != "json":
        console.print("[red]--format must be json[/red]")
        raise typer.Exit(code=EXIT_BAD_INPUT)
    omitted: list[tuple[str, str]] = []
    for token in omit_edge or []:
        try:
            omitted.append(parse_omit_edge_token(token))
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    result = _graph(path.resolve())
    cyclicity_now, sccs = metrics_without_edges(result, omitted)
    candidates = []
    if not omitted:
        for cand in candidate_feedback_arc_sets(result):
            candidates.append(
                {
                    "label": cand.label,
                    "totalWeight": cand.total_weight,
                    "edges": [
                        {
                            "importer": e.importer,
                            "imported": e.imported,
                            "weight": e.weight,
                            "line": e.line,
                        }
                        for e in cand.edges
                    ],
                }
            )
    payload = {
        "cyclicity": cyclicity_now,
        "cycleCount": len(sccs),
        "cycles": [{"modules": list(s)} for s in sccs],
        "candidates": candidates,
        "omitted": [{"importer": a, "imported": b} for a, b in omitted],
        "note": "Preview only — no files were edited.",
    }
    typer.echo(json.dumps(payload, indent=JSON_INDENT))


@graph_app.command("would-cycle")
def graph_would_cycle(
    from_module: str = typer.Option(..., "--from", help="Importer module"),
    to_module: str = typer.Option(..., "--to", help="Imported module"),
    path: Path = typer.Option(Path("."), "--path"),
) -> None:
    """Exit 1 if adding importer→imported would enlarge a runtime cycle."""
    result = _graph(path.resolve())
    check = would_create_cycle(result, importer=from_module, imported=to_module)
    console.print(check.detail)
    if check.would_create_or_enlarge:
        raise typer.Exit(code=1)


_MAP_FORMATS = frozenset({"json", "text", "mermaid"})
_EMPTY_OUTLINE = "flowchart LR\n  %% no module edges"


def _collapsed(text: str) -> str:
    return " ".join(text.split())


def _skipped_note(gaps: list[str]) -> str:
    if not gaps:
        return "graph skipped"
    return _collapsed("; ".join(gaps))


def _skipped_text_lines(gaps: list[str]) -> list[str]:
    if not gaps:
        return ["graph skipped"]
    return [_collapsed(gap) for gap in gaps]


def _skipped_payload(gaps: list[str]) -> dict:
    notes = list(gaps) if gaps else ["graph skipped"]
    return {
        "status": "skipped",
        "notes": notes,
        "isolatedModules": 0,
        "outline": {
            "mermaid": _EMPTY_OUTLINE,
            "nodesKept": 0,
            "nodesTotal": 0,
            "edgesKept": 0,
            "edgesTotal": 0,
            "edges": [],
        },
        "packages": {"source": "modules", "depth": None, "groups": [], "edges": []},
        "communities": [],
    }


def _map_text_lines(mapped: dict) -> list[str]:
    lines = [str(note) for note in mapped["notes"]]
    for edge in mapped["packages"]["edges"]:
        lines.append(f"{edge['importer']} → {edge['imported']}")
    for row in mapped["communities"]:
        lines.append(
            f"{row['id']} {row['label']} {len(row['members'])} {row['cohesion']}"
        )
    return lines


@graph_app.command("map")
def graph_map(
    path: Path = typer.Option(Path("."), "--path"),
    fmt: str = typer.Option("json", "--format", help="json, text, or mermaid"),
) -> None:
    """Dependency outline, package rollup, and communities from the import graph. No LLM."""
    chosen = fmt.strip().lower()
    if chosen not in _MAP_FORMATS:
        typer.echo("--format must be json, text, or mermaid", err=True)
        raise typer.Exit(code=EXIT_BAD_INPUT)

    root = path.resolve()
    cfg = load_config(root)
    read_repo = analyse_repo_graph
    analysed = read_repo(root, config=cfg.graph)
    if analysed.status == GraphStatus.FAILED:
        for gap in analysed.durability_gaps:
            typer.echo(gap, err=True)
        raise typer.Exit(code=EXIT_NOT_READY)

    if analysed.status == GraphStatus.SKIPPED:
        note = _skipped_note(analysed.durability_gaps)
        typer.echo(note, err=True)
        if chosen == "mermaid":
            typer.echo(f"%% graph skipped: {note}")
        elif chosen == "text":
            for line in _skipped_text_lines(analysed.durability_gaps):
                typer.echo(line)
        else:
            typer.echo(json.dumps(_skipped_payload(analysed.durability_gaps), indent=JSON_INDENT))
        return

    mapped = build_graph_map(analysed).as_dict()
    if chosen == "json":
        typer.echo(json.dumps(mapped, indent=JSON_INDENT))
        return
    if chosen == "text":
        for line in _map_text_lines(mapped):
            typer.echo(line)
        return
    typer.echo(mapped["outline"]["mermaid"])
