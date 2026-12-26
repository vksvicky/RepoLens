"""A saved coverage closure is stale once a band pass re-ran live."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from repolens.pipeline.deep_pass import _apply_coverage_closure
from repolens.pipeline.pass_timing import (
    close_pass_timings,
    live_band_pass_ran,
    open_pass_timings,
    record_pass_timing,
    resumed_pass_timing,
)
from repolens.schema import FindingReport, PassTiming, Summary
from tests.pipeline_deep_support import _pass_report, ollama_deep_config

_MISSED = ["arch.solid_srp", "arch.solid_dip"]


def _closure(raw_dir: Path, rows: list[PassTiming], analyze: MagicMock) -> list[PassTiming]:
    token = open_pass_timings()
    try:
        for row in rows:
            record_pass_timing(row)
        with patch("repolens.llm_structured.analyze_structured", analyze):
            _apply_coverage_closure(
                FindingReport(confidence=70, summary=Summary()),
                list(_MISSED),
                cfg=ollama_deep_config(),
                prog=MagicMock(),
                raw_dir=raw_dir,
            )
    finally:
        found = close_pass_timings(token)
    return found


def _live(name: str) -> PassTiming:
    return PassTiming(passName=name, outcome="live")


def _resumed_bands() -> list[PassTiming]:
    return [resumed_pass_timing(name) for name in ("p1", "p2", "p3")]


def _analyze() -> MagicMock:
    return MagicMock(
        return_value=_pass_report(
            title="closure", file="a.py", priority="P3", coverage_na=[]
        )
    )


def test_live_band_pass_is_detected_only_for_band_passes() -> None:
    token = open_pass_timings()
    try:
        assert live_band_pass_ran() is False
        record_pass_timing(resumed_pass_timing("p3"))
        record_pass_timing(_live("coverage"))
        assert live_band_pass_ran() is False
        record_pass_timing(_live("p3"))
        assert live_band_pass_ran() is True
    finally:
        close_pass_timings(token)


def test_live_band_pass_is_false_outside_a_timing_scope() -> None:
    assert live_band_pass_ran() is False


def test_given_every_band_resumed_then_the_saved_closure_is_reused(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    analyze = _analyze()
    _closure(raw_dir, _resumed_bands(), analyze)

    rows = _closure(raw_dir, _resumed_bands(), analyze)

    assert analyze.call_count == 1
    assert rows[-1].passName == "coverage"
    assert rows[-1].outcome == "resumed"


def test_given_p3_ran_live_then_the_saved_closure_is_asked_again(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    analyze = _analyze()
    _closure(raw_dir, _resumed_bands(), analyze)

    live_p3 = [*_resumed_bands()[:2], _live("p3")]
    rows = _closure(raw_dir, live_p3, analyze)

    assert analyze.call_count == 2
    assert rows[-1].passName == "coverage"
    assert rows[-1].outcome == "live"
