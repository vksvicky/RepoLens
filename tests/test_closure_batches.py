"""The checklist follow-up asks one band at a time, at most ten questions per call."""

from __future__ import annotations

import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from repolens.pipeline.deep_pass import CLOSURE_BATCH_SIZE, _apply_coverage_closure, closure_batches
from repolens.pipeline.pass_timing import (
    close_pass_timings,
    combine_pass_timings,
    open_pass_timings,
)
from repolens.schema import FindingReport, PassTiming, Summary
from tests.pipeline_deep_support import ollama_deep_config

_SEC = ["sec.injection", "sec.rate_abuse", "sec.build_release"]
_REL = ["rel.concurrency", "rel.edge_cases"]
_ARCH = [f"arch.q{index:02d}" for index in range(19)]
_ID_LINE = re.compile(r"^- ([a-z]+\.[a-z0-9_]+)$", re.MULTILINE)


# --- Batches ------------------------------------------------------------------------


def test_this_runs_twenty_four_questions_become_four_band_calls() -> None:
    batches = closure_batches([*_SEC, *_REL, *_ARCH])

    assert batches == [_SEC, _REL, _ARCH[:10], _ARCH[10:]]


def test_mixed_order_is_grouped_by_band_in_first_seen_order() -> None:
    batches = closure_batches(["arch.dry", "sec.ssrf", "arch.kiss", "rel.performance"])

    assert batches == [["arch.dry", "arch.kiss"], ["sec.ssrf"], ["rel.performance"]]


@pytest.mark.parametrize(
    ("count", "sizes"),
    [(0, []), (1, [1]), (CLOSURE_BATCH_SIZE, [10]), (CLOSURE_BATCH_SIZE + 1, [10, 1])],
)
def test_batch_size_boundaries(count: int, sizes: list[int]) -> None:
    ids = [f"arch.q{index:02d}" for index in range(count)]

    assert [len(batch) for batch in closure_batches(ids)] == sizes


def test_every_question_is_asked_exactly_once() -> None:
    ids = [*_SEC, *_REL, *_ARCH, "custom.check"]

    flat = [cid for batch in closure_batches(ids) for cid in batch]

    assert sorted(flat) == sorted(ids)
    assert max(len(batch) for batch in closure_batches(ids)) <= CLOSURE_BATCH_SIZE


def test_duplicate_ids_are_asked_once() -> None:
    assert closure_batches(["arch.dry", "arch.dry"]) == [["arch.dry"]]


# --- One call per batch -------------------------------------------------------------


def _answer(prompt: str, *_args, **_kwargs) -> MagicMock:
    asked = [found.group(1) for found in _ID_LINE.finditer(prompt)]
    gaps = [f"coverage:{cid}: N/A — answered in its own call" for cid in asked]
    return MagicMock(
        report=FindingReport(confidence=70, summary=Summary(), durabilityGaps=gaps),
        raw_text="x" * 100,
        layer="strict",
    )


def _run(project: Path, missed: list[str], analyze: MagicMock) -> tuple[FindingReport, list]:
    raw_dir = project / "raw"
    raw_dir.mkdir(exist_ok=True)
    token = open_pass_timings()
    try:
        with patch("repolens.llm_structured.analyze_structured", analyze):
            report = _apply_coverage_closure(
                FindingReport(confidence=70, summary=Summary()),
                missed,
                cfg=ollama_deep_config(),
                prog=MagicMock(),
                raw_dir=raw_dir,
            )
    finally:
        rows = close_pass_timings(token)
    return report, rows


def test_each_batch_is_its_own_call_and_all_answers_merge(tmp_path: Path) -> None:
    analyze = MagicMock(side_effect=_answer)

    report, rows = _run(tmp_path, [*_SEC, *_REL, *_ARCH], analyze)

    assert analyze.call_count == 4
    for call in analyze.call_args_list:
        asked = [line for line in call.args[0].splitlines() if line.startswith("- arch.q")]
        assert len(asked) <= CLOSURE_BATCH_SIZE
    answered = {gap.split(":")[1] for gap in report.durabilityGaps}
    assert answered == {*_SEC, *_REL, *_ARCH}
    assert [row.passName for row in rows] == ["coverage"]


def test_a_batch_with_no_report_does_not_stop_the_others(tmp_path: Path) -> None:
    empty = MagicMock(report=None, raw_text="", layer="degraded")
    analyze = MagicMock(side_effect=[empty, *(_answer(p) for p in ["- rel.edge_cases"])])

    report, _rows = _run(tmp_path, ["sec.ssrf", "rel.edge_cases"], analyze)

    assert analyze.call_count == 2
    assert report.durabilityGaps == ["coverage:rel.edge_cases: N/A — answered in its own call"]


def test_the_closure_prompt_includes_the_project_context(tmp_path: Path) -> None:
    notes = tmp_path / "docs" / "THREAT_MODEL.md"
    notes.parent.mkdir()
    notes.write_text("Project config is untrusted.\n", encoding="utf-8")
    analyze = MagicMock(side_effect=_answer)

    _run(tmp_path, ["sec.ssrf"], analyze)

    prompt = analyze.call_args.args[0]
    assert "Project config is untrusted." in prompt
    assert "docs/THREAT_MODEL.md" in prompt


def test_saved_batches_are_reused_on_the_next_run(tmp_path: Path) -> None:
    analyze = MagicMock(side_effect=_answer)
    _run(tmp_path, [*_SEC, *_ARCH], analyze)

    _report, rows = _run(tmp_path, [*_SEC, *_ARCH], analyze)

    assert analyze.call_count == 3
    assert rows == [PassTiming(passName="coverage", outcome="resumed")]


# --- Combined timing ----------------------------------------------------------------


def test_live_batches_add_up_to_one_row() -> None:
    rows = [
        PassTiming(
            passName="coverage",
            outcome="live",
            queueWaitSeconds=1.0,
            timeToFirstTokenSeconds=16.0,
            generationSeconds=40.0,
            promptChars=900,
            outputChars=1000,
            charsPerSecond=25.0,
        ),
        PassTiming(
            passName="coverage",
            outcome="live",
            queueWaitSeconds=0.5,
            timeToFirstTokenSeconds=15.0,
            generationSeconds=60.0,
            promptChars=800,
            outputChars=2000,
            charsPerSecond=33.3,
        ),
        PassTiming(passName="coverage", outcome="resumed"),
    ]

    row = combine_pass_timings("coverage", rows)

    assert row == PassTiming(
        passName="coverage",
        outcome="live",
        queueWaitSeconds=1.5,
        timeToFirstTokenSeconds=31.0,
        generationSeconds=100.0,
        promptChars=1700,
        outputChars=3000,
        charsPerSecond=30.0,
    )


def test_all_saved_batches_stay_a_saved_row() -> None:
    rows = [PassTiming(passName="coverage", outcome="resumed")] * 2

    assert combine_pass_timings("coverage", rows) == PassTiming(
        passName="coverage", outcome="resumed"
    )


def test_a_live_batch_without_a_first_token_keeps_that_field_empty() -> None:
    rows = [PassTiming(passName="coverage", outcome="live", promptChars=10, outputChars=0)]

    row = combine_pass_timings("coverage", rows)

    assert row.timeToFirstTokenSeconds is None
    assert row.generationSeconds is None
    assert row.charsPerSecond is None
