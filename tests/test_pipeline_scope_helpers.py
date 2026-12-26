"""Small helpers on the review collect and support paths."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from repolens.pipeline.run_collect import _apply_scope_flags
from repolens.pipeline.run_support import (
    _complexity_ai_prefix,
    _git_sha,
    _scanned_kinds,
    _status_summary,
)


def test_sentinel_scope_defaults_scanners_to_auto() -> None:
    state = SimpleNamespace(
        git_diff_requested=False,
        git_diff=None,
        git_diff_base_cli="keep",
        git_changed_paths=["src/app.py"],
        ci=False,
        mode="sentinel",
        scanners=None,
    )
    _apply_scope_flags(state)  # type: ignore[arg-type]
    assert state.scanners == "auto"
    assert state.git_changed_paths == []


def test_complexity_prefix_is_empty_when_the_pass_is_off() -> None:
    cfg = SimpleNamespace(complexity=SimpleNamespace(enabled=False))
    assert _complexity_ai_prefix(Path("."), None, cfg) == ""


def test_scanned_kinds_are_empty_without_an_inventory() -> None:
    assert _scanned_kinds(SimpleNamespace(fast_files=None)) == []


def test_status_summary_reads_the_generator() -> None:
    gen = SimpleNamespace(summary=lambda: "halfway")
    assert _status_summary(gen)() == "halfway"


def test_git_sha_is_absent_when_git_cannot_run(monkeypatch, tmp_path: Path) -> None:
    def boom(*_args, **_kwargs):
        raise OSError("git missing")

    monkeypatch.setattr("subprocess.run", boom)
    assert _git_sha(tmp_path) is None
