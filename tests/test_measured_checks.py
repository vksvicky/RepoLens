"""Fast Brain closes the architecture checks it measured."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from repolens.config import CoverageConfig
from repolens.measured_checks import FastBrainFacts, fast_brain_checks
from repolens.pipeline import ReviewRun, run_review
from repolens.pipeline.deep_exec_coverage import _seeded_coverage
from repolens.schema import ComplexityBlock, Issue, Severity, TestingInventoryBlock
from tests.pipeline_deep_support import ollama_deep_config, recording_band_analyze

_MEASURED = {
    "arch.structure_size",
    "arch.readability_complexity",
    "arch.duplication",
    "arch.testing",
}


def _mega(file: str) -> Issue:
    return Issue(
        severity=Severity.MEDIUM,
        priority="P3",
        category="heuristic.mega_file",
        file=file,
        line=1,
        title="Mega file",
        explanation="",
        impact="",
        recommendedFix="split",
        codeExample="",
        source="heuristic",
    )


def _facts(**overrides) -> FastBrainFacts:
    base = {
        "files_scanned": 1347,
        "heur_result": SimpleNamespace(
            issues=[_mega("a.py"), _mega("b.py")], near_clone_clusters=3
        ),
        "complexity": ComplexityBlock(functionsAnalysed=3917, maxCyclomatic=21, maxCognitive=30),
        "testing": TestingInventoryBlock(testFileCount=250, testCaseCount=1702),
        "near_clones": True,
        "mega_file_lines": 500,
    }
    base.update(overrides)
    return FastBrainFacts(**base)


def test_given_a_full_fast_brain_run_then_all_four_checks_close_with_facts() -> None:
    checks = fast_brain_checks(_facts())

    assert set(checks) == _MEASURED
    assert "1,347 files" in checks["arch.structure_size"]
    assert "2 at or over 500 lines" in checks["arch.structure_size"]
    assert "3,917 functions" in checks["arch.readability_complexity"]
    assert "max cyclomatic 21" in checks["arch.readability_complexity"]
    assert "3 near-clone cluster(s)" in checks["arch.duplication"]
    assert "250 test file(s)" in checks["arch.testing"]
    assert "1,702 test case(s)" in checks["arch.testing"]
    assert all(note.startswith("Fast Brain") for note in checks.values())


def test_given_no_files_scanned_then_nothing_is_closed() -> None:
    assert fast_brain_checks(_facts(files_scanned=0)) == {}


def test_given_heuristics_did_not_run_then_size_and_duplication_stay_open() -> None:
    checks = fast_brain_checks(_facts(heur_result=None))

    assert "arch.structure_size" not in checks
    assert "arch.duplication" not in checks
    assert {"arch.readability_complexity", "arch.testing"} <= set(checks)


def test_given_near_clones_off_then_duplication_stays_open() -> None:
    assert "arch.duplication" not in fast_brain_checks(_facts(near_clones=False))


def test_given_no_functions_measured_then_complexity_stays_open() -> None:
    zero = ComplexityBlock(functionsAnalysed=0)
    assert "arch.readability_complexity" not in fast_brain_checks(_facts(complexity=zero))
    assert "arch.readability_complexity" not in fast_brain_checks(_facts(complexity=None))


def test_given_test_inventory_off_then_testing_stays_open() -> None:
    assert "arch.testing" not in fast_brain_checks(_facts(testing=None))


def test_a_clean_inventory_with_zero_tests_is_still_a_measured_answer() -> None:
    empty = TestingInventoryBlock(testFileCount=0, testCaseCount=0)
    assert "0 test file(s)" in fast_brain_checks(_facts(testing=empty))["arch.testing"]


def test_project_config_answer_wins_over_the_measurement() -> None:
    cfg = ollama_deep_config()
    cfg.coverage = CoverageConfig(na={"arch.testing": "Tests live in another repository."})

    na, covered = _seeded_coverage(
        cfg,
        full_audit=False,
        change_set=None,
        measured=fast_brain_checks(_facts()),
    )

    assert na["arch.testing"] == "Tests live in another repository."
    assert "arch.testing" not in covered
    assert covered["arch.structure_size"].startswith("Fast Brain")


def test_deep_review_closes_measured_checks_before_the_model_is_asked(
    tmp_path: Path,
) -> None:
    (tmp_path / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_app.py").write_text(
        "def test_add():\n    assert 1 + 1 == 2\n", encoding="utf-8"
    )
    calls: list[str] = []

    with patch(
        "repolens.llm_structured.analyze_structured",
        side_effect=recording_band_analyze(calls),
    ):
        result = run_review(ReviewRun(
            path=tmp_path,
            mode="review",
            config=ollama_deep_config(),
            out_dir=tmp_path / "out",
            scanners="off",
            deep=True,
        ))

    coverage = result.report.coverage
    assert coverage is not None
    assert _MEASURED <= set(coverage.covered)
    assert not _MEASURED & set(coverage.missed)
    assert coverage.coveredNotes["arch.testing"].startswith("Fast Brain")
