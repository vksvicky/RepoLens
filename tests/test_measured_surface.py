"""Inventory facts close a checklist question only when the surface is absent."""

from __future__ import annotations

from pathlib import Path

from repolens.coverage import CoverageResult, answer_measured_checklist
from repolens.inventory import FileEntry
from repolens.na_truth import inventory_facts_for_closure, reject_false_na_claims


def _write(root: Path, relative: str, text: str) -> FileEntry:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return FileEntry(path=path, relative=relative, size=path.stat().st_size, priority_band=1)


def test_absent_surfaces_are_marked_out_of_scope(tmp_path: Path) -> None:
    files = [_write(tmp_path, "README.md", "plain notes\n")]
    coverage = CoverageResult(
        missed=[
            "sec.authn_authz",
            "sec.upload_path",
            "rel.concurrency",
            "rel.error_recovery",
        ]
    )
    answer_measured_checklist(coverage, [], files=files)
    assert coverage.missed == []
    assert "no login" in coverage.na["sec.authn_authz"].lower()
    assert "no upload" in coverage.na["sec.upload_path"].lower()
    assert "no concurrent" in coverage.na["rel.concurrency"].lower()
    assert "no exception" in coverage.na["rel.error_recovery"].lower()


def test_present_surfaces_stay_open(tmp_path: Path) -> None:
    files = [
        _write(tmp_path, "src/login.py", "def login(user):\n    return user\n"),
        _write(tmp_path, "src/unpack.py", "import zipfile\n"),
        _write(tmp_path, "src/pool.py", "from concurrent.futures import ThreadPoolExecutor\n"),
        _write(
            tmp_path,
            "src/recover.py",
            "def load():\n    try:\n        return 1\n    except OSError:\n        raise\n",
        ),
    ]
    coverage = CoverageResult(
        missed=[
            "sec.authn_authz",
            "sec.upload_path",
            "rel.concurrency",
            "rel.error_recovery",
        ]
    )
    answer_measured_checklist(coverage, [], files=files)
    assert coverage.missed == [
        "sec.authn_authz",
        "sec.upload_path",
        "rel.concurrency",
        "rel.error_recovery",
    ]
    assert coverage.na == {}


def test_author_path_does_not_count_as_auth(tmp_path: Path) -> None:
    files = [_write(tmp_path, "docs/author.md", "written by the author\n")]
    coverage = CoverageResult(missed=["sec.authn_authz"])
    answer_measured_checklist(coverage, [], files=files)
    assert "sec.authn_authz" in coverage.na
    kept = reject_false_na_claims(
        ["coverage:sec.authn_authz: N/A — No login or permission surface"],
        files,
    )
    assert any(gap.startswith("coverage:sec.authn_authz:") for gap in kept)


def test_login_file_rejects_an_auth_absence_claim(tmp_path: Path) -> None:
    files = [_write(tmp_path, "src/login.py", "def login():\n    return 1\n")]
    kept = reject_false_na_claims(
        ["coverage:sec.authn_authz: N/A — No authentication in this repository"],
        files,
    )
    assert not any(gap.startswith("coverage:sec.authn_authz:") for gap in kept)
    assert any(gap.startswith("hallucination_residual:sec.authn_authz") for gap in kept)


def test_closure_facts_name_surfaces_that_exist(tmp_path: Path) -> None:
    files = [
        _write(tmp_path, "src/login.py", "def login():\n    return 1\n"),
        _write(tmp_path, "src/pool.py", "import threading\n"),
    ]
    facts = inventory_facts_for_closure(files)
    assert "Inventory has a login, token, or permission surface." in facts
    assert "Inventory has concurrent work." in facts
    assert "Inventory has no upload or archive extract." not in facts


def test_hint_lists_and_test_files_do_not_count_as_auth(tmp_path: Path) -> None:
    files = [
        _write(tmp_path, "src/inventory.py", 'HINTS = ("jwt", "oauth", "rbac")\n'),
        _write(tmp_path, "tests/test_login.py", "def test_login():\n    assert True\n"),
    ]
    coverage = CoverageResult(missed=["sec.authn_authz"])
    answer_measured_checklist(coverage, [], files=files)
    assert "sec.authn_authz" in coverage.na


def test_measured_checklist_without_files_leaves_those_questions_open() -> None:
    coverage = CoverageResult(missed=["sec.authn_authz", "rel.concurrency"])
    answer_measured_checklist(coverage, [])
    assert coverage.missed == ["sec.authn_authz", "rel.concurrency"]


def test_present_surface_reopens_a_false_out_of_scope(tmp_path: Path) -> None:
    files = [_write(tmp_path, "src/login.py", "def login():\n    return 1\n")]
    coverage = CoverageResult(na={"sec.authn_authz": "No login in this repository"})
    answer_measured_checklist(coverage, [], files=files)
    assert coverage.missed == ["sec.authn_authz"]
    assert "sec.authn_authz" not in coverage.na


def test_covered_auth_stays_covered_when_the_surface_is_absent(tmp_path: Path) -> None:
    files = [_write(tmp_path, "README.md", "plain notes\n")]
    coverage = CoverageResult(covered=["sec.authn_authz"])
    answer_measured_checklist(coverage, [], files=files)
    assert coverage.covered == ["sec.authn_authz"]
    assert coverage.na == {}


def test_empty_inventory_adds_no_surface_facts() -> None:
    from repolens.measured_surface import surface_facts

    assert surface_facts([]) == []

