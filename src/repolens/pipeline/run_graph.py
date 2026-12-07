"""Import-graph phase for a review. Kept out of the shared helper so that file stays short."""

from __future__ import annotations

import subprocess
from pathlib import Path


def _run_graph_phase(state) -> None:
    from repolens.graph import analyse_repo_graph
    from repolens.graph.findings import cycles_to_issues
    from repolens.graph.unreferenced import (
        declared_entry_points,
        still_imported_after_change,
        unreferenced_modules,
    )
    from repolens.schema import GraphBlock

    state.graph_issues = []
    state.graph_block = None
    state.graph_gaps = []
    state.graph_result = None
    if not any(Path(f.relative).suffix == ".py" for f in state.fast_files):
        return
    gres = analyse_repo_graph(state.root, config=state.cfg.graph)
    state.graph_result = gres
    state.graph_gaps = list(gres.durability_gaps)
    state.graph_issues = cycles_to_issues(
        gres, critical_scc_size=state.cfg.graph.critical_scc_size
    )
    removed: list[tuple[str, str]] = []
    if state.git_diff_requested:
        removed = _removed_imports_for_review(state)
    state.graph_block = GraphBlock(
        status=gres.status.value,
        cyclicity=gres.cyclicity,
        cycleCount=len(gres.cycles),
        moduleCount=gres.module_count,
        packageCount=len(gres.packages),
        unreferencedModules=unreferenced_modules(
            gres, entry_points=declared_entry_points(state.root)
        ),
        stillImported=[
            {"module": module, "importers": importers}
            for module, importers in still_imported_after_change(gres, removed)
        ],
    )
    state.prog.detail(
        f"Import graph: {state.graph_block.cycleCount} cycle group(s), "
        f"{len(state.graph_issues)} finding(s), cyclicity={state.graph_block.cyclicity}"
    )


def _removed_imports_for_review(state) -> list[tuple[str, str]]:
    """Import lines deleted between the review base and HEAD."""
    from repolens.git_refs import git_available, is_safe_git_ref, resolve_diff_base
    from repolens.graph.unreferenced import removed_imports_from_diff

    if not git_available(state.root):
        return []
    base = resolve_diff_base(cli_base=state.git_diff_base_cli, cwd=state.root)
    if base is None or not is_safe_git_ref(base):
        return []
    completed = subprocess.run(
        ["git", "diff", "-U0", f"{base}...HEAD"],
        cwd=state.root,
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        return []
    return removed_imports_from_diff(completed.stdout or "")
