"""The MCP registry file names the server that already ships."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER_NAME = "io.github.vksvicky/repolens"


def test_server_json_names_the_existing_pypi_package() -> None:
    payload = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert payload["name"] == SERVER_NAME
    assert payload["version"] == "1.3.1"
    assert len(payload["description"]) <= 100
    assert "remotes" not in payload
    package = payload["packages"][0]
    assert package["registryType"] == "pypi"
    assert package["registryBaseUrl"] == "https://pypi.org"
    assert package["identifier"] == "repolens-audit"
    assert package["version"] == "1.3.1"
    assert package["runtimeHint"] == "uvx"
    assert package["transport"] == {"type": "stdio"}


def test_readme_carries_the_registry_name() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"mcp-name: {SERVER_NAME}" in readme
    publishing = (ROOT / "docs" / "publishing.md").read_text(encoding="utf-8")
    assert "does not publish the registry entry" in publishing
    assert "uvx --from 'repolens-audit[mcp]==1.3.1' repolens-mcp" in publishing
