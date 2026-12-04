"""``repolens mcp config`` prints the server entry and writes only with --write."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from repolens.cli import app
from repolens.mcp.config import mcp_server_config, write_mcp_config

runner = CliRunner()


def test_config_names_the_server_and_the_repo(tmp_path: Path) -> None:
    payload = mcp_server_config(tmp_path)
    server = payload["mcpServers"]["repolens"]
    assert server["command"] == "repolens-mcp"
    assert server["args"] == ["--path", str(tmp_path.resolve())]


def test_print_does_not_touch_editor_files(tmp_path: Path) -> None:
    result = runner.invoke(app, ["mcp", "config", "--path", str(tmp_path)])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["mcpServers"]["repolens"]["command"] == "repolens-mcp"
    assert not (tmp_path / ".cursor" / "mcp.json").exists()
    assert not (tmp_path / ".mcp.json").exists()


def test_write_merges_one_editor_and_keeps_other_servers(tmp_path: Path) -> None:
    cursor = tmp_path / ".cursor"
    cursor.mkdir()
    (cursor / "mcp.json").write_text(
        json.dumps({"mcpServers": {"other": {"command": "other"}}}),
        encoding="utf-8",
    )
    written = write_mcp_config(tmp_path, "cursor")
    assert written == [cursor / "mcp.json"]
    saved = json.loads((cursor / "mcp.json").read_text(encoding="utf-8"))
    assert saved["mcpServers"]["other"]["command"] == "other"
    assert saved["mcpServers"]["repolens"]["args"][0] == "--path"
    assert not (tmp_path / ".mcp.json").exists()


def test_write_leaves_a_string_server_map_untouched(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    original = '{"mcpServers": "repolens"}\n'
    path.write_text(original, encoding="utf-8")
    try:
        write_mcp_config(tmp_path, "claude")
    except ValueError:
        assert path.read_text(encoding="utf-8") == original
    else:
        raise AssertionError("mcpServers must be an object")


def test_write_leaves_a_non_object_config_untouched(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    path.write_text("[]\n", encoding="utf-8")
    try:
        write_mcp_config(tmp_path, "claude")
    except ValueError:
        assert path.read_text(encoding="utf-8") == "[]\n"
    else:
        raise AssertionError("a JSON list is not an editor config")


def test_write_flag_rejects_an_unknown_editor(tmp_path: Path) -> None:
    result = runner.invoke(app, ["mcp", "config", "--path", str(tmp_path), "--write", "vim"])
    assert result.exit_code == 2
    assert not (tmp_path / ".cursor" / "mcp.json").exists()
    assert not (tmp_path / ".mcp.json").exists()
