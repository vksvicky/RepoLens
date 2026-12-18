"""Re-check one confirmed finding with Fast Brain. No model."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from repolens.heuristics.runner import RunHeuristics, run_heuristics
from repolens.inventory import FileEntry
from repolens.issue_ids import stable_id
from repolens.schema import Issue

RUNTIME_FILE = "(runtime)"


@dataclass(frozen=True)
class VerifyVerdict:
    status: str
    detail: str


_SINGLE_FILE = {
    "heuristic.mega_file",
    "heuristic.deep_nesting",
    "heuristic.large_function",
    "heuristic.transport_tls",
    "heuristic.scripts_hygiene",
    "heuristic.todo_density",
    "heuristic.logging_secret",
    "heuristic.swallowed_exception",
    "heuristic.logging_eager",
    "heuristic.long_parameter_list",
    "heuristic.magic_number",
    "heuristic.boolean_flag",
}
_COUNT_IN_TITLE = {
    "heuristic.mega_file",
    "heuristic.deep_nesting",
    "heuristic.large_function",
    "heuristic.todo_density",
    "heuristic.long_parameter_list",
    "heuristic.magic_number",
}
_MULTI_FILE_DETAIL = (
    "This check spans multiple files. Re-run repolens review --scanners-only."
)


def _refuse(issue: Issue) -> VerifyVerdict | None:
    if issue.source == "llm":
        return VerifyVerdict(
            status="refused",
            detail="A review note is not re-scanned. Verify a confirmed Fast Brain finding.",
        )
    if issue.file == RUNTIME_FILE or issue.source == "scanner":
        return VerifyVerdict(
            status="refused",
            detail=(
                "This command only re-checks a Fast Brain finding. "
                "A runtime URL or a scanner finding is refused. "
                "Re-run the scanner or the DAST tool."
            ),
        )
    if issue.source in {"graph", "architecture"} or issue.category not in _SINGLE_FILE:
        return VerifyVerdict(status="refused", detail=_MULTI_FILE_DETAIL)
    return None


def _inside_root(root: Path, relative: str) -> Path | None:
    root_res = root.resolve()
    path = (root_res / relative).resolve()
    if not path.is_relative_to(root_res):
        return None
    return path


def _same_finding(wanted: Issue, fresh: Issue) -> bool:
    if fresh.category != wanted.category or fresh.file != wanted.file:
        return False
    if wanted.category in _COUNT_IN_TITLE:
        return True
    sid = fresh.stableId or stable_id(
        category=fresh.category, file=fresh.file, title=fresh.title
    )
    expected = wanted.stableId or stable_id(
        category=wanted.category, file=wanted.file, title=wanted.title
    )
    return sid == expected


def verify_one(root: Path, issue: Issue) -> VerifyVerdict:
    refused = _refuse(issue)
    if refused is not None:
        return refused
    path = _inside_root(root, issue.file)
    if path is None:
        return VerifyVerdict(
            status="refused",
            detail="That file is outside the repository.",
        )
    if not path.is_file():
        return VerifyVerdict(status="gone", detail=f"{issue.file} is no longer in the tree.")
    entry = FileEntry(
        path=path, relative=issue.file, size=path.stat().st_size, priority_band=3
    )
    found = run_heuristics(RunHeuristics(root=root, entries=[entry], workers=1))
    for fresh in found.issues:
        if _same_finding(issue, fresh):
            return VerifyVerdict(
                status="still_present",
                detail=f"Still present: {fresh.title} ({fresh.file}:{fresh.line}).",
            )
    return VerifyVerdict(status="gone", detail="Fast Brain did not report this finding again.")
