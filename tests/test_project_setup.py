"""Project setup writes an editable skip list into .repolens.toml."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from repolens.cli.app import app
from repolens.project_setup import setup_project


def test_setup_writes_detected_editor_and_vendor_skips(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    plugin = tmp_path / ".obsidian" / "plugins"
    plugin.mkdir(parents=True)
    (plugin / "tex.js").write_text("const x = 1;\n", encoding="utf-8")
    vendor = tmp_path / "vendor" / "lib"
    vendor.mkdir(parents=True)
    (vendor / "dep.py").write_text("y = 2\n", encoding="utf-8")

    written = setup_project(tmp_path)
    text = written.read_text(encoding="utf-8")
    assert written == tmp_path / ".repolens.toml"
    assert "**/.obsidian/**" in text
    assert "**/vendor/**" in text
    assert "src/" not in text


def test_setup_keeps_existing_keys_and_skip_paths(tmp_path: Path) -> None:
    (tmp_path / ".repolens.toml").write_text(
        "[deep]\nrole_packs = true\nskip_paths = [\"scratch.py\"]\n",
        encoding="utf-8",
    )
    (tmp_path / ".obsidian").mkdir()
    setup_project(tmp_path)
    text = (tmp_path / ".repolens.toml").read_text(encoding="utf-8")
    assert "role_packs = true" in text
    assert "scratch.py" in text
    assert "**/.obsidian/**" in text


def test_setup_cli_writes_the_project_file(tmp_path: Path) -> None:
    (tmp_path / "vendor").mkdir()
    result = CliRunner().invoke(app, ["setup", "--path", str(tmp_path)])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert (tmp_path / ".repolens.toml").is_file()
    assert "**/vendor/**" in (tmp_path / ".repolens.toml").read_text(encoding="utf-8")


def test_setup_cli_rejects_invalid_project_toml(tmp_path: Path) -> None:
    (tmp_path / ".repolens.toml").write_text("skip_paths = [\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["setup", "--path", str(tmp_path)])
    assert result.exit_code == 2
    assert (tmp_path / ".repolens.toml").read_text(encoding="utf-8") == "skip_paths = [\n"


def test_setup_cli_rejects_a_missing_directory(tmp_path: Path) -> None:
    missing = tmp_path / "no-such-tree"
    result = CliRunner().invoke(app, ["setup", "--path", str(missing)])
    assert result.exit_code == 2


def test_setup_cli_rejects_an_empty_path() -> None:
    result = CliRunner().invoke(app, ["setup", "--path", "  "])
    assert result.exit_code == 2


def test_setup_inserts_skip_paths_under_an_existing_deep_table(tmp_path: Path) -> None:
    (tmp_path / ".repolens.toml").write_text("[deep]\nrole_packs = true\n", encoding="utf-8")
    (tmp_path / "vendor").mkdir()
    setup_project(tmp_path)
    text = (tmp_path / ".repolens.toml").read_text(encoding="utf-8")
    assert "role_packs = true" in text
    assert "**/vendor/**" in text


def test_setup_appends_a_deep_table_when_the_file_has_none(tmp_path: Path) -> None:
    (tmp_path / ".repolens.toml").write_text("[general]\nmax_files = 200", encoding="utf-8")
    (tmp_path / ".obsidian").mkdir()
    setup_project(tmp_path)
    text = (tmp_path / ".repolens.toml").read_text(encoding="utf-8")
    assert "[general]" in text
    assert "max_files = 200" in text
    assert "[deep]" in text
    assert "**/.obsidian/**" in text


def test_setup_cli_rejects_a_non_list_skip_paths_value(tmp_path: Path) -> None:
    original = '[deep]\nskip_paths = "scratch.py"\n'
    (tmp_path / ".repolens.toml").write_text(original, encoding="utf-8")
    result = CliRunner().invoke(app, ["setup", "--path", str(tmp_path)])
    assert result.exit_code == 2
    assert (tmp_path / ".repolens.toml").read_text(encoding="utf-8") == original


def _write_context(root: Path, *relatives: str) -> None:
    for relative in relatives:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# notes\n", encoding="utf-8")


def test_setup_lists_missing_product_design_and_threat_model(tmp_path: Path) -> None:
    from repolens.project_setup import context_file_lines

    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    lines = context_file_lines(tmp_path)

    assert lines == [
        "Missing context files:",
        "  docs/PRODUCT.md — product principles",
        "  docs/DESIGN.md — design principles",
        "  docs/THREAT_MODEL.md — what this project protects",
    ]
    assert not (tmp_path / "docs" / "PRODUCT.md").exists()


def test_setup_finds_context_files_in_docs_or_at_the_root(tmp_path: Path) -> None:
    from repolens.project_setup import context_file_lines

    _write_context(tmp_path, "docs/PRODUCT.md", "DESIGN.md", "THREAT_MODEL.md")

    assert context_file_lines(tmp_path) == [
        "Context files found: docs/PRODUCT.md, DESIGN.md, THREAT_MODEL.md",
    ]


def test_a_security_policy_is_not_a_threat_model(tmp_path: Path) -> None:
    from repolens.project_setup import context_file_lines

    _write_context(tmp_path, "docs/SECURITY.md", "SECURITY.md")

    text = "\n".join(context_file_lines(tmp_path))
    assert "docs/THREAT_MODEL.md" in text
    assert "SECURITY.md" not in text


def test_an_empty_context_file_is_still_missing(tmp_path: Path) -> None:
    from repolens.project_setup import context_file_lines

    path = tmp_path / "docs" / "PRODUCT.md"
    path.parent.mkdir()
    path.write_text("  \n", encoding="utf-8")

    assert "docs/PRODUCT.md" in "\n".join(context_file_lines(tmp_path))


def test_setup_cli_reports_missing_context_and_still_writes_the_config(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["setup", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.stdout + result.stderr
    assert (tmp_path / ".repolens.toml").is_file()
    assert "Missing context files:" in result.stderr
    assert "docs/THREAT_MODEL.md" in result.stderr
    assert not (tmp_path / "docs" / "THREAT_MODEL.md").exists()


def test_setup_cli_reports_found_context_files(tmp_path: Path) -> None:
    _write_context(tmp_path, "docs/PRODUCT.md", "docs/DESIGN.md", "docs/THREAT_MODEL.md")
    result = CliRunner().invoke(app, ["setup", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.stdout + result.stderr
    assert "Context files found:" in result.stderr
    assert "Missing context files:" not in result.stderr


def test_setup_drops_blank_existing_skip_paths(tmp_path: Path) -> None:
    (tmp_path / ".repolens.toml").write_text(
        '[deep]\nskip_paths = ["", "scratch.py"]\n',
        encoding="utf-8",
    )
    setup_project(tmp_path)
    text = (tmp_path / ".repolens.toml").read_text(encoding="utf-8")
    assert "scratch.py" in text
    assert '""' not in text
