"""Literal masking for JavaScript, Go, and Rust line checks."""

from __future__ import annotations

import subprocess
import sys

from repolens.heuristics.polyglot import _mask_literals


def test_unmatched_backtick_with_backslashes_returns_quickly() -> None:
    line = "`" + "\\" * 40
    script = (
        "from repolens.heuristics.polyglot import _mask_literals\n"
        f"_mask_literals({line!r})\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
        timeout=1,
    )
    assert completed.returncode == 0, completed.stderr


def test_closed_template_literal_is_masked() -> None:
    masked = _mask_literals("console.log(`user_password`);")
    assert "user_password" not in masked
    assert '""' in masked


def test_escaped_quote_stays_inside_the_literal() -> None:
    masked = _mask_literals(r'const s = "a\"user_password";')
    assert "user_password" not in masked


def test_unmatched_backtick_is_left_in_place() -> None:
    line = "`" + "\\" * 40
    assert _mask_literals(line) == line


def test_logging_hits_finish_on_unmatched_backtick_line() -> None:
    text = "console.log(user_password, `" + "\\" * 40 + "\n"
    script = (
        "from repolens.heuristics.polyglot import logging_hits\n"
        f"hits = logging_hits({text!r}, '.js', is_test=False)\n"
        "assert any(row[0] == 'heuristic.logging_secret' for row in hits)\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
        timeout=1,
    )
    assert completed.returncode == 0, completed.stderr
