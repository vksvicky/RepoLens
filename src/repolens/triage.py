"""CI triage routing: when/whether the LLM runs, and on which files (Phase 6.3)."""

from __future__ import annotations

from dataclasses import dataclass, field

from repolens.config import CiConfig
from repolens.schema import FindingReport, Issue, IssueSource, Severity

_SCANNER_CATEGORIES = frozenset(
    {"gitleaks", "semgrep", "osv", "trivy", "checkov"}
)
_SEVERITY_ORDER = {
    Severity.LOW: 1,
    Severity.MEDIUM: 2,
    Severity.HIGH: 3,
    Severity.CRITICAL: 4,
}
_FLOOR_ALIASES = {
    "LOW": Severity.LOW,
    "MEDIUM": Severity.MEDIUM,
    "HIGH": Severity.HIGH,
    "CRITICAL": Severity.CRITICAL,
}


@dataclass
class TriagePlan:
    """Outcome of triage routing before the LLM stage."""

    should_invoke_llm: bool
    llm_bypassed: bool
    pack_files: list[str]
    hit_issues: list[Issue] = field(default_factory=list)
    triage_hits: int = 0
    truncated: bool = False
    notes: list[str] = field(default_factory=list)


def _norm_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _meets_floor(issue: Issue, floor: str) -> bool:
    key = (floor or "HIGH").strip().upper()
    floor_sev = _FLOOR_ALIASES.get(key, Severity.HIGH)
    return _SEVERITY_ORDER[issue.severity] >= _SEVERITY_ORDER[floor_sev]


def infer_issue_source(issue: Issue) -> IssueSource:
    """Best-effort source tag for gating and provenance."""
    if issue.source in {"scanner", "heuristic", "llm", "graph"}:
        return issue.source  # type: ignore[return-value]
    cat = (issue.category or "").strip().lower()
    if cat == "arch.import_cycle":
        return "graph"
    if cat in _SCANNER_CATEGORIES or any(m in cat for m in _SCANNER_CATEGORIES):
        return "scanner"
    if cat.startswith("heuristic.") or cat.startswith("pack."):
        return "heuristic"
    return "llm"


def stamp_issue_sources(
    issues: list[Issue],
    *,
    default_llm: bool = False,
) -> list[Issue]:
    """Fill missing ``source`` from category heuristics."""
    out: list[Issue] = []
    for issue in issues:
        if issue.source in {"scanner", "heuristic", "llm", "graph"}:
            out.append(issue)
            continue
        cat = (issue.category or "").strip().lower()
        if cat == "arch.import_cycle":
            out.append(issue.model_copy(update={"source": "graph"}))
        elif cat in _SCANNER_CATEGORIES or any(m in cat for m in _SCANNER_CATEGORIES):
            out.append(issue.model_copy(update={"source": "scanner"}))
        elif cat.startswith("heuristic.") or cat.startswith("pack."):
            out.append(issue.model_copy(update={"source": "heuristic"}))
        else:
            stamped = issue.model_copy(update={"source": "llm"}) if default_llm else issue
            out.append(stamped)
    return out


def _changed_path_set(changed_files: list[str] | None) -> set[str] | None:
    """None means no diff filter. An empty list matches no files."""
    if changed_files is None:
        return None
    return {_norm_path(path) for path in changed_files}


def _counts_as_triage_hit(
    issue: Issue,
    *,
    include_heuristics: bool,
    floor: str,
    changed_set: set[str] | None,
) -> bool:
    source = infer_issue_source(issue)
    if source == "scanner":
        allowed = True
    elif include_heuristics and source == "heuristic":
        allowed = True
    else:
        allowed = False
    if not allowed or not _meets_floor(issue, floor):
        return False
    path = _norm_path(issue.file)
    return changed_set is None or path in changed_set


def _collect_triage_hits(
    scanner_issues: list[Issue],
    heuristic_issues: list[Issue] | None,
    *,
    include_heuristics: bool,
    floor: str,
    changed_set: set[str] | None,
) -> list[Issue]:
    pool = list(scanner_issues)
    if include_heuristics and heuristic_issues:
        pool.extend(heuristic_issues)
    return [
        issue
        for issue in pool
        if _counts_as_triage_hit(
            issue,
            include_heuristics=include_heuristics,
            floor=floor,
            changed_set=changed_set,
        )
    ]


def _clean_triage_plan(
    config: CiConfig,
    available: list[str],
    *,
    include_heuristics: bool,
) -> TriagePlan:
    if config.llm_on_clean_diff:
        return TriagePlan(
            should_invoke_llm=True,
            llm_bypassed=False,
            pack_files=list(available),
            triage_hits=0,
            notes=["triage: llm_on_clean_diff — LLM allowed despite clean scanners"],
        )
    clean_what = "scanners/heuristics" if include_heuristics else "scanners"
    return TriagePlan(
        should_invoke_llm=False,
        llm_bypassed=True,
        pack_files=[],
        triage_hits=0,
        notes=[f"triage: {clean_what} clean at severity floor — LLM bypassed"],
    )


def _ordered_hit_paths(hits: list[Issue]) -> list[str]:
    """First-seen hit paths. Kept even when they are outside the inventory pack."""
    ordered: list[str] = []
    seen: set[str] = set()
    for issue in hits:
        path = _norm_path(issue.file)
        if path in seen:
            continue
        seen.add(path)
        ordered.append(path)
    return ordered


def _cap_triage_pack(ordered: list[str], max_files: int) -> tuple[list[str], bool, list[str]]:
    limit = max(1, int(max_files))
    if len(ordered) <= limit:
        return ordered, False, []
    note = (
        f"triage: truncated pack to max_triage_files={limit} "
        f"(had {len(ordered)} hit file(s))"
    )
    return ordered[:limit], True, [note]


def triage_llm_plan(
    scanner_issues: list[Issue],
    *,
    available_files: list[str],
    config: CiConfig,
    changed_files: list[str] | None = None,
    heuristic_issues: list[Issue] | None = None,
    include_heuristics: bool = False,
) -> TriagePlan:
    """Decide whether to invoke the LLM and which files enter the pack.

    When ``triage_routing`` is off, the full ``available_files`` pack is kept
    and the LLM may run (caller still applies dry-run / scanners-only).

    Phase 6.11: optional Fast Brain heuristic hits can join scanner hits when
    ``include_heuristics`` is True (fail-on remains scanner-preferring in CI).
    ``changed_files=[]`` is an empty diff and matches no hit paths.
    """
    available = [_norm_path(path) for path in available_files]
    if not config.triage_routing:
        return TriagePlan(
            should_invoke_llm=True,
            llm_bypassed=False,
            pack_files=list(available),
            notes=[],
        )

    hits = _collect_triage_hits(
        scanner_issues,
        heuristic_issues,
        include_heuristics=include_heuristics,
        floor=config.severity_floor,
        changed_set=_changed_path_set(changed_files),
    )
    if not hits:
        return _clean_triage_plan(
            config, available, include_heuristics=include_heuristics
        )

    ordered, truncated, notes = _cap_triage_pack(
        _ordered_hit_paths(hits), config.max_triage_files
    )
    return TriagePlan(
        should_invoke_llm=True,
        llm_bypassed=False,
        pack_files=ordered,
        hit_issues=hits,
        triage_hits=len(hits),
        truncated=truncated,
        notes=notes,
    )


def select_pack_entries(files: list, pack_files: list[str]) -> list:
    """Filter inventory ``FileEntry`` list to triage pack paths."""
    want = {_norm_path(p) for p in pack_files}
    selected = [f for f in files if _norm_path(getattr(f, "relative", str(f))) in want]
    if selected:
        return selected
    # Fall back: keep original order filtered loosely by suffix match
    return [
        f
        for f in files
        if any(_norm_path(getattr(f, "relative", "")) == p for p in pack_files)
    ]


def _outside_scanner_gate(issue: Issue) -> bool:
    return infer_issue_source(issue) not in {"scanner", "graph"}


def fail_on_triggered(
    report: FindingReport,
    fail_on: str | None,
    *,
    scanner_only: bool = False,
    changed_only: bool = False,
) -> bool:
    """True when any finding meets the severity threshold.

    When ``scanner_only`` is True (CI default), LLM/heuristic rows do not fail
    the gate — scanners remain the production gate.

    When ``changed_only`` is True, a finding fails the gate only when its file
    is in the git change-set (``diffStatus == "new"``). The finding stays in
    the report either way.
    """
    if not fail_on:
        return False
    order = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    key = fail_on.upper()
    if key not in order:
        raise ValueError(
            f"Invalid --fail-on severity {fail_on!r}; use CRITICAL|HIGH|MEDIUM|LOW"
        )
    threshold = order[key]
    for issue in report.issues:
        if scanner_only and _outside_scanner_gate(issue):
            continue
        if changed_only and issue.diffStatus != "new":
            continue
        if order[issue.severity.value] >= threshold:
            return True
    return False
