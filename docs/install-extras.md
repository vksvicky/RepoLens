# RepoLens install extras (`[dev]`, `[scanners]`, …)

## What this is (and is not)

`[dev]`, `[scanners]`, `[graph]`, `[local-ml]`, `[mcp]`, and `[architecture]` are **optional pip extras for the RepoLens package itself**.

| | |
|--|--|
| **They live in** | This repository’s [`pyproject.toml`](../pyproject.toml) → `[project.optional-dependencies]` |
| **They apply when** | You **install RepoLens** (`pip install …`) |
| **They do not live in** | The projects you *review* (`acme-api`, etc.) — those apps do not need a `[dev]` extra for RepoLens to work |

So this is **not** “project-to-project” for every repo on your machine. Only people who install or develop **RepoLens** choose these extras. When you run `repolens review --path /path/to/acme-api`, you are using the already-installed CLI; `acme-api` does not define `[dev]` / `[scanners]`.

<!-- BEGIN optional-dependencies -->
## What each extra installs

**Source of truth:** [`pyproject.toml`](../pyproject.toml). If this table disagrees, trust that file and update this page. CI (`tests/test_docs_extras.py`) fails when a package from `pyproject.toml` is missing below.

| Extra | Install (from a RepoLens clone) | Packages pulled in | Purpose |
|-------|----------------------------------|--------------------|---------|
| **dev** | `pip install -e ".[dev]"` | `pytest`, `pytest-cov`, `ruff`, `mypy`, `tree-sitter`, `tree-sitter-language-pack` | Tests + lint for RepoLens contributors / dogfood (includes `[graph]` parsers) |
| **scanners** | `pip install -e ".[scanners]"` | `semgrep` only | Semgrep via pip — **not** gitleaks/osv |
| **graph** | `pip install -e ".[graph]"` | `tree-sitter`, `tree-sitter-language-pack` | JS/TS/Go/Rust/C# import edges + large-function spans |
| **local-ml** | `pip install -e ".[local-ml]"` | `sentence-transformers` | Optional local learning embeddings |
| **mcp** | `pip install -e ".[mcp]"` | `mcp` | Optional `repolens-mcp`: graph queries plus `repolens_what_breaks`. `repolens mcp config` prints the entry without this extra. |
| **architecture** | `pip install -e ".[architecture]"` | `PyYAML` | Architecture DSL YAML load (also a core dep; extra is explicit) |
| **vertex** | `pip install -e ".[vertex]"` | `google-auth` | Optional ADC for `provider=vertex` (env token works without this) |
| **bedrock** | `pip install -e ".[bedrock]"` | `botocore` | Optional Bedrock tooling; Converse stream + SigV4 work without it |

Combine: `pip install -e ".[dev,scanners,mcp]"`.  
Runtime only: `pip install -e .`

### After PyPI (same extra names)

```bash
pip install "repolens-audit[scanners]==1.3.1"
pip install "repolens-audit[dev]"          # contributor tooling
# Console script remains: repolens
```

From git without a local clone (unreleased tip):

```bash
pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"
```
<!-- END optional-dependencies -->

## Scanners: pip extra vs `plugins install`

| Tool | How you get it |
|------|----------------|
| Semgrep | `pip install "repolens-audit[scanners]"` **or** `repolens plugins install semgrep` |
| gitleaks, osv-scanner | `repolens plugins install …` (native binaries) — **not** in the `[scanners]` pip extra |

Details: [scanners.md](./scanners.md).  
Cross-OS walkthrough: [try-on-your-repo.md](./try-on-your-repo.md).
