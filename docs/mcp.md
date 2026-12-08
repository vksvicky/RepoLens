# RepoLens MCP (G3)

Optional **secondary** query surface for AI agents. Humans and CI should still run `repolens check` / `repolens check architecture` as the primary gate — agents are **not** expected to call MCP before every edit.

## Install

```bash
pip install 'repolens-audit[mcp]'
```

Entry point: `repolens-mcp`.

The registry record is [`server.json`](../server.json). It names `io.github.vksvicky/repolens` and the PyPI package `repolens-audit` at `1.3.1`. The transport is stdio. Run the same server with the extra installed:

```bash
uvx --from 'repolens-audit[mcp]==1.3.1' repolens-mcp
```

This checkout records that entry and does not publish it. Details: [publishing.md](./publishing.md#mcp-registry).

## Cursor / Claude config

Print the entry. This does not change an editor file:

```bash
repolens mcp config --path /absolute/path/to/your/repo
```

Write it only when you pass `--write`. `cursor` updates `.cursor/mcp.json` in that repo. `claude` updates `.mcp.json`. `both` writes both. Other servers already in the file stay. A file that is not a JSON object, or an `mcpServers` value that is not an object, is left unchanged.

```json
{
  "mcpServers": {
    "repolens": {
      "command": "repolens-mcp",
      "args": ["--path", "/absolute/path/to/your/repo"]
    }
  }
}
```

## Tools

| Tool | Role |
|------|------|
| `repolens_check_dependency(from, to)` | Reject if the proposed edge creates/worsens a **runtime** cycle. Allow ≠ architectural approval until G4 DSL exists. |
| `repolens_would_create_cycle(from, to)` | Explicit cycle-group detail |
| `repolens_query_dependencies(file)` / `repolens_query_dependents(file)` | Reachability only |
| `repolens_get_legal_imports(file)` | **G4:** DSL `allowed_imports` ∩ analysed modules |
| `repolens_what_breaks(paths)` | Callers, companions, and tests for comma-separated changed files. Same facts as `repolens breaks`. No model. |

Hot path is deterministic (grimp + in-memory BFS). **No LLM** inside these tools. Latency budget: local graph analysis for the repo root, then millisecond queries.

## Related CLI

- `repolens mcp config` — print the server entry, or write it with `--write`
- `repolens check --diff` — G2 cyclicity ratchet  
- `repolens check architecture` — G4 boundary verify + FAS candidates  

Design: zugel-comparison-and-roadmap.md.
