"""Architecture checklist answers that Fast Brain already measured.

Each answer is a fact from a deterministic Fast Brain run. A check stays open
when its measurement did not run, so a skipped tool never closes a question.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from repolens.schema import ComplexityBlock, TestingInventoryBlock

_MEGA_CATEGORY = "heuristic.mega_file"


@dataclass(frozen=True)
class FastBrainFacts:
    files_scanned: int
    heur_result: Any | None
    complexity: ComplexityBlock | None
    testing: TestingInventoryBlock | None
    near_clones: bool
    mega_file_lines: int


def _size_note(facts: FastBrainFacts) -> str:
    mega = sum(1 for issue in facts.heur_result.issues if issue.category == _MEGA_CATEGORY)
    return (
        f"Fast Brain measured file size on {facts.files_scanned:,} files "
        f"({mega} at or over {facts.mega_file_lines} lines)."
    )


def _complexity_note(block: ComplexityBlock) -> str:
    return (
        f"Fast Brain measured complexity on {block.functionsAnalysed:,} functions "
        f"(max cyclomatic {block.maxCyclomatic}, max cognitive {block.maxCognitive})."
    )


def _duplication_note(facts: FastBrainFacts) -> str:
    clusters = facts.heur_result.near_clone_clusters
    return f"Fast Brain ran near-clone detection: {clusters} near-clone cluster(s)."


def _testing_note(block: TestingInventoryBlock) -> str:
    return (
        f"Fast Brain counted {block.testFileCount:,} test file(s) "
        f"and {block.testCaseCount:,} test case(s)."
    )


def fast_brain_checks(facts: FastBrainFacts) -> dict[str, str]:
    """Checklist id → measurement fact for each check Fast Brain answered."""
    if facts.files_scanned <= 0:
        return {}
    checks: dict[str, str] = {}
    if facts.heur_result is not None:
        checks["arch.structure_size"] = _size_note(facts)
        if facts.near_clones:
            checks["arch.duplication"] = _duplication_note(facts)
    if facts.complexity is not None and facts.complexity.functionsAnalysed > 0:
        checks["arch.readability_complexity"] = _complexity_note(facts.complexity)
    if facts.testing is not None:
        checks["arch.testing"] = _testing_note(facts.testing)
    return checks


def fast_brain_checks_for_run(state: Any) -> dict[str, str]:
    """Read the finished Fast Brain phase off a review run."""
    cfg = state.cfg
    complexity = getattr(state, "complexity_result", None)
    testing = getattr(state, "testing_result", None)
    return fast_brain_checks(FastBrainFacts(
        files_scanned=len(state.fast_files or []),
        heur_result=getattr(state, "heur_result", None),
        complexity=complexity.block if complexity is not None and cfg.complexity.enabled else None,
        testing=testing.block if testing is not None and cfg.testing.inventory else None,
        near_clones=cfg.fast_brain.near_clones.enabled,
        mega_file_lines=cfg.deep.mega_file_lines,
    ))
