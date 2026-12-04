"""Editor MCP config for the RepoLens server. Printing does not write a file."""

from __future__ import annotations

import json
from pathlib import Path

_EDITOR_FILES = {
    "cursor": Path(".cursor") / "mcp.json",
    "claude": Path(".mcp.json"),
}


def _server_entry(root: Path) -> dict[str, object]:
    return {
        "command": "repolens-mcp",
        "args": ["--path", str(root.expanduser().resolve())],
    }


def mcp_server_config(root: Path) -> dict[str, object]:
    """The MCP client entry for this repository."""
    return {"mcpServers": {"repolens": _server_entry(root)}}


def editor_targets(choice: str) -> list[str]:
    """cursor, claude, or both. Anything else is rejected."""
    key = choice.strip().lower()
    if key == "both":
        return ["cursor", "claude"]
    if key not in _EDITOR_FILES:
        raise ValueError("editor must be cursor, claude, or both")
    return [key]


def write_mcp_config(root: Path, choice: str) -> list[Path]:
    """Merge the RepoLens server into the named editor file. Other servers stay."""
    root = root.expanduser().resolve()
    server = _server_entry(root)
    written: list[Path] = []
    for editor in editor_targets(choice):
        path = root / _EDITOR_FILES[editor]
        path.parent.mkdir(parents=True, exist_ok=True)
        current = _read_object(path)
        servers = _server_map(path, current)
        servers["repolens"] = server
        current["mcpServers"] = servers
        path.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
        written.append(path)
    return written


def _server_map(path: Path, current: dict[str, object]) -> dict[str, object]:
    raw = current.get("mcpServers", {})
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError(f"{path} mcpServers is not an object")
    return dict(raw)


def _read_object(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not a JSON object") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} is not a JSON object")
    return loaded
