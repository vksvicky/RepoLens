"""UI, database, and security questions close from the inventory, or reopen a false N/A."""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from repolens.config import RepoLensConfig
from repolens.coverage import CoverageResult, answer_measured_checklist
from repolens.inventory import FileEntry
from repolens.schema import FindingReport, Summary

_UI_IDS = ["arch.frontend", "arch.a11y", "arch.i18n", "arch.pwa", "arch.database"]
_SEC_IDS = ["sec.redos", "sec.transport_tls", "sec.log_injection"]


def _write(root: Path, relative: str, text: str = "x = 1\n") -> FileEntry:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return FileEntry(path=path, relative=relative, size=path.stat().st_size, priority_band=1)


def _cli_repo(root: Path) -> list[FileEntry]:
    """A Python CLI: report samples and docs pages are not a UI."""
    return [
        _write(root, "src/cli.py", "def main(argv):\n    return len(argv)\n"),
        _write(root, "README.md", "# Tool\n"),
        _write(root, "reports/samples/report.html", "<html></html>\n"),
        _write(root, "docs/page.html", "<html></html>\n"),
        _write(root, "tests/test_cli.py", "import sqlite3\nimport gettext\n"),
    ]


# --- Right: a CLI with no UI, translations, or database --------------------------


def test_a_cli_repo_closes_the_ui_and_database_questions(tmp_path: Path) -> None:
    coverage = CoverageResult(missed=list(_UI_IDS))
    answer_measured_checklist(coverage, [], files=_cli_repo(tmp_path))

    assert coverage.missed == []
    assert "no ui files" in coverage.na["arch.frontend"].lower()
    assert "no ui files" in coverage.na["arch.a11y"].lower()
    assert "no translation" in coverage.na["arch.i18n"].lower()
    assert "no web app manifest or service worker" in coverage.na["arch.pwa"].lower()
    assert "no database" in coverage.na["arch.database"].lower()


def test_plain_code_closes_the_three_security_questions(tmp_path: Path) -> None:
    files = [_write(tmp_path, "src/maths.py", "def add(a, b):\n    return a + b\n")]
    coverage = CoverageResult(missed=list(_SEC_IDS))
    answer_measured_checklist(coverage, [], files=files)

    assert coverage.missed == []
    assert "no regular expressions" in coverage.na["sec.redos"].lower()
    assert "no network" in coverage.na["sec.transport_tls"].lower()
    assert "no logging" in coverage.na["sec.log_injection"].lower()


# --- Each surface keeps its question open ----------------------------------------


@pytest.mark.parametrize(
    ("relative", "text", "cid"),
    [
        ("web/App.tsx", "export const App = () => null;\n", "arch.frontend"),
        ("web/App.tsx", "export const App = () => null;\n", "arch.a11y"),
        ("app/templates/index.html", "<html></html>\n", "arch.frontend"),
        ("web/style.scss", "body {}\n", "arch.a11y"),
        ("web/Card.vue", "<template></template>\n", "arch.frontend"),
        ("public/sw.js", "self.addEventListener('fetch', () => {});\n", "arch.pwa"),
        ("public/app.webmanifest", "{}\n", "arch.pwa"),
        ("web/boot.js", "navigator.serviceWorker.register('/w.js');\n", "arch.pwa"),
        ("locales/en.json", "{}\n", "arch.i18n"),
        ("po/fr.po", 'msgid "a"\n', "arch.i18n"),
        ("src/text.py", "import gettext\n", "arch.i18n"),
        ("src/store.py", "import sqlite3\n", "arch.database"),
        ("src/orm.py", "from sqlalchemy import create_engine\n", "arch.database"),
        ("db/migrations/0001_init.py", "x = 1\n", "arch.database"),
        ("db/schema.sql", "CREATE TABLE t (id int);\n", "arch.database"),
        ("src/match.py", "import re\nPAT = re.compile('a+')\n", "sec.redos"),
        ("web/check.js", "const ok = /^a+$/.test(value);\n", "sec.redos"),
        ("src/fetch.py", "import httpx\n", "sec.transport_tls"),
        ("src/fetch.py", "from urllib.request import urlopen\n", "sec.transport_tls"),
        ("web/api.ts", "await fetch(url);\n", "sec.transport_tls"),
        ("src/log.py", "import logging\nlogging.getLogger(__name__)\n", "sec.log_injection"),
        ("web/log.js", "console.log(value);\n", "sec.log_injection"),
    ],
)
def test_a_present_surface_keeps_the_question_open(
    tmp_path: Path, relative: str, text: str, cid: str
) -> None:
    coverage = CoverageResult(missed=[cid])
    answer_measured_checklist(coverage, [], files=[_write(tmp_path, relative, text)])

    assert coverage.missed == [cid]
    assert cid not in coverage.na


# --- Boundary: near misses do not count as a surface -----------------------------


def test_words_that_contain_redis_or_sql_do_not_count_as_a_database(tmp_path: Path) -> None:
    files = [
        _write(tmp_path, "src/share.py", "def redistribute(sqlish):\n    return sqlish\n"),
        _write(tmp_path, "docs/schema.sql", "CREATE TABLE t (id int);\n"),
    ]
    coverage = CoverageResult(missed=["arch.database"])
    answer_measured_checklist(coverage, [], files=files)

    assert "arch.database" in coverage.na


def test_a_covered_question_stays_covered(tmp_path: Path) -> None:
    coverage = CoverageResult(covered=["arch.frontend"])
    answer_measured_checklist(coverage, [], files=_cli_repo(tmp_path))

    assert coverage.covered == ["arch.frontend"]
    assert coverage.na == {}


def test_an_unlisted_question_is_not_added(tmp_path: Path) -> None:
    coverage = CoverageResult(missed=["arch.dry"])
    answer_measured_checklist(coverage, [], files=_cli_repo(tmp_path))

    assert coverage.missed == ["arch.dry"]
    assert "arch.frontend" not in coverage.na


# --- Inverse: a false model N/A is reopened and says why -------------------------


def test_a_false_model_na_is_reopened_and_reported(tmp_path: Path) -> None:
    files = [_write(tmp_path, "src/match.py", "import re\nimport logging\nre.compile('a')\n")]
    coverage = CoverageResult(
        na={
            "sec.redos": "The repository does not use regular expressions.",
            "sec.log_injection": "The repository does not log user input.",
            "arch.pwa": "No service worker.",
        }
    )
    reopened = answer_measured_checklist(coverage, [], files=files)

    assert sorted(coverage.missed) == ["sec.log_injection", "sec.redos"]
    assert coverage.na == {"arch.pwa": "Inventory has no web app manifest or service worker."}
    assert reopened == {
        "sec.redos": "The repository does not use regular expressions.",
        "sec.log_injection": "The repository does not log user input.",
    }


def test_stamping_names_the_contradiction_for_a_reopened_question(tmp_path: Path) -> None:
    from repolens.pipeline.deep_exec_coverage import _stamp_coverage_and_themes
    from repolens.pipeline.deep_job import DeepJob

    files = [_write(tmp_path, "src/store.py", "import sqlite3\n")]
    stamped = _stamp_coverage_and_themes(
        DeepJob(
            report=FindingReport(confidence=90, summary=Summary()),
            coverage=CoverageResult(na={"arch.database": "There is no database."}),
            pass_confidences={},
            prog=MagicMock(),
            unique_ids=["arch.database"],
            files=files,
        )
    )

    assert stamped.coverage is not None
    assert stamped.coverage.missed == ["arch.database"]
    assert stamped.coverage.missedNotes["arch.database"] == "Inventory contradicts N/A."


# --- Cross-check: the closure is not asked what the inventory already answered --


def test_the_closure_only_asks_questions_the_inventory_cannot_answer(tmp_path: Path) -> None:
    from repolens.pipeline.deep_exec_coverage import _run_coverage_closure_if_needed
    from repolens.pipeline.deep_job import DeepJob

    asked: list[list[str]] = []

    def fake_closure(current, missed, **_kwargs):
        asked.append(list(missed))
        return current

    with (
        patch("repolens.llm.model_lock.bind_lock_context", return_value="tok"),
        patch("repolens.llm.model_lock.reset_lock_context"),
        patch("repolens.pipeline.deep_pass._apply_coverage_closure", side_effect=fake_closure),
        patch("repolens.pipeline.pass_resume.snapshot_finished"),
    ):
        _report, after = _run_coverage_closure_if_needed(
            DeepJob(
                report=FindingReport(confidence=80, summary=Summary()),
                coverage=CoverageResult(missed=[*_UI_IDS, "arch.dry"]),
                unique_ids=[*_UI_IDS, "arch.dry"],
                cfg=RepoLensConfig(),
                prog=MagicMock(),
                raw_dir=tmp_path,
                root=tmp_path,
                files=_cli_repo(tmp_path),
                parts=[],
                heur_issues=[],
                finished_labels=[],
                fmt="md",
            )
        )

    assert asked == [["arch.dry"]]
    assert after.missed == ["arch.dry"]


def test_no_closure_call_when_the_inventory_answers_everything(tmp_path: Path) -> None:
    from repolens.pipeline.deep_exec_coverage import _run_coverage_closure_if_needed
    from repolens.pipeline.deep_job import DeepJob

    closure = MagicMock()
    with patch("repolens.pipeline.deep_pass._apply_coverage_closure", closure):
        _report, after = _run_coverage_closure_if_needed(
            DeepJob(
                report=FindingReport(confidence=80, summary=Summary()),
                coverage=CoverageResult(missed=["arch.frontend", "arch.pwa"]),
                unique_ids=["arch.frontend", "arch.pwa"],
                cfg=RepoLensConfig(),
                prog=MagicMock(),
                root=tmp_path,
                files=_cli_repo(tmp_path),
            )
        )

    closure.assert_not_called()
    assert after.missed == []


# --- Error: unreadable inputs ------------------------------------------------------


def test_a_missing_file_does_not_stop_the_check(tmp_path: Path) -> None:
    gone = FileEntry(path=tmp_path / "gone.py", relative="src/gone.py", size=0, priority_band=1)
    coverage = CoverageResult(missed=["arch.database"])
    answer_measured_checklist(coverage, [], files=[gone])

    assert "arch.database" in coverage.na


def test_no_inventory_leaves_the_questions_open() -> None:
    coverage = CoverageResult(missed=list(_UI_IDS))
    assert answer_measured_checklist(coverage, []) == {}
    assert coverage.missed == _UI_IDS


# --- Performance -------------------------------------------------------------------


def test_two_thousand_files_are_checked_quickly(tmp_path: Path) -> None:
    files = [
        _write(tmp_path, f"src/pkg{index % 20}/mod{index}.py", "def f():\n    return 1\n")
        for index in range(2000)
    ]
    coverage = CoverageResult(missed=[*_UI_IDS, *_SEC_IDS])

    started = time.perf_counter()
    answer_measured_checklist(coverage, [], files=files)

    assert time.perf_counter() - started < 2.0
    assert coverage.missed == []
