# RepoLens

<!-- mcp-name: io.github.vksvicky/repolens -->

<p align="center"><img src="https://raw.githubusercontent.com/vksvicky/RepoLens/v1.3.1/docs/assets/repolens-logo.svg" alt="RepoLens" width="128"></p>

<p align="center"><img src="https://raw.githubusercontent.com/vksvicky/RepoLens/v1.3.1/docs/assets/repolens-banner.svg" alt="RepoLens" width="640"></p>

<p align="center"><img src="https://raw.githubusercontent.com/vksvicky/RepoLens/v1.3.1/docs/assets/repolens-badge.svg" alt="RepoLens: audited"></p>

**See into any repository—security, reliability, and architecture—before you ship.**

RepoLens is an open-source CLI for a structured review of a project on your machine, or cloned from GitHub, Bitbucket, Hugging Face, or any Git URL. It runs **P1 → P2 → P3** (security, then bugs and reliability, then architecture) and writes a Markdown report. Critical and High findings include impact, a fix, and a code example.

It is a local CLI. There is no hosted dashboard. Scanners, tests, and your existing CI stay in place. RepoLens adds one portable report you can run anywhere.

> **`repolens-audit==1.3.1`** · CLI: `repolens` · Python 3.11+  
> This release keeps the `repolens` command, exit codes 0–4, report schema 1.0, and the five scanners until 2.0.0.  
> [Sample report](https://github.com/vksvicky/RepoLens/blob/main/reports/samples/sample_audit_report.md) · [PDF](https://github.com/vksvicky/RepoLens/blob/main/reports/samples/sample_audit_report.pdf) · [Phase tracker](https://github.com/vksvicky/RepoLens/blob/main/docs/phases.md)

A report is evidence, not a “% secure” score. If you will read the report and not run the tool, start with [RepoLens in plain language](https://github.com/vksvicky/RepoLens/blob/main/docs/for-everyone.md).

## Fast Brain and Slow Brain

A review has three lanes. They look at different amounts of the tree, and they finish on different clocks.

| Lane | What it does | How much it sees | How long |
|---|---|---|---|
| **Fast Brain** | Fixed checks, with no model. Findings and a quality scorecard. | The matched tree, up to 10,000 files | Seconds |
| **Slow Brain** | The model writes the P1, P2, and P3 explanation. | A chosen set, 200 files by default. The report states the count. | Minutes to hours. A local 32B model spends that time reading each new prompt, then writing the answer. |
| **Scanners** | Gitleaks, Semgrep, OSV, Trivy, and Checkov. | The tree, except skip paths | Seconds to a few minutes |

Fast Brain records, on the matched files: files and functions that are too long, deep nesting, near-duplicate blocks, long parameter lists, boolean flags the function branches on, repeated numbers, logging mistakes (a secret in a log, a dropped traceback, a message built before the call), plain HTTP, missing secret patterns in `.gitignore`, CI and standards gaps, and script hygiene. On Python it also counts cyclomatic and cognitive complexity, and it counts test files and test cases. The import graph, for Python cycles, runs beside Fast Brain.

Slow Brain is one model request per band: Security, then Reliability, then Architecture, then a short Review questions pass when coverage is still open. Each request is a new prompt, so a model already in memory still reads that prompt from the start and then writes the JSON answer. A saved pass whose files still match is kept and is not run again.

Which flags turn a lane on: [command-atlas.md](https://github.com/vksvicky/RepoLens/blob/main/docs/command-atlas.md#fast-brain-vs-slow-brain-commands--examples).

## Install and run

```bash
pip install "repolens-audit[scanners]==1.3.1"
repolens init --provider ollama    # or openai, anthropic, deepseek, none
repolens setup --path .
repolens review --path .
```

`init` writes the user model config. `setup` writes `.repolens.toml` skip paths for the project under review. `review` writes the report. A scanners-only gate can skip `init`:

```bash
repolens which pr
repolens review --preset pr --path .
```

`pr` runs scanners and does not call a model. `repolens which audit` prints the full due-diligence command. The other names are `changed`, `release`, `security`, and `architecture`. An unknown name exits 2 and lists the names.

The distribution name is `repolens-audit` and the command is `repolens`:

```bash
uvx --from repolens-audit repolens which pr
```

`repolens badge --out repolens-badge.svg` writes the packaged 130×20 pill. It does not fetch anything.

Each report records the command you typed and the flags that actually ran.

From a clone, for contributors: `pip install -e ".[dev]"`. Optional extras (`scanners`, `dev`, `local-ml`) are in [install-extras.md](https://github.com/vksvicky/RepoLens/blob/main/docs/install-extras.md).

## Commands

| Command | What it does |
|---------|--------------|
| `repolens which` | Print the command for `pr`, `changed`, `release`, `audit`, `security`, or `architecture` |
| `repolens review` | Full review: P1 + P2 + P3 |
| `repolens audit` | Due diligence in one command (`--preset release`, plus the ratchet and verify) |
| `repolens sentinel` | Security only (P1) |
| `repolens architecture` | Architecture and production readiness |
| `repolens init` | Choose a cloud key, Ollama, or no model. A later run asks before it overwrites the existing config |
| `repolens setup` | Write `.repolens.toml` skip paths for editor and vendor trees. The file stays editable. Setup also reports missing `docs/PRODUCT.md`, `docs/DESIGN.md`, and `docs/THREAT_MODEL.md`. A review sends a short excerpt of those files to the model |
| `repolens plugins` | Optional scanners: `status`, `list`, `install` |
| `repolens explain` | One finding, with a diagram |
| `repolens verify` | Re-check one confirmed Fast Brain finding on that file. No model and no scanner |
| `repolens export` | Full gate HTML (`--report-html`), evidence zip, or board summary. PDF needs pandoc |
| `repolens check --diff` | Cyclicity ratchet for CI. Baseline: `repolens baseline` |
| `repolens breaks` | Callers, missing companions, and importing tests for a git change |
| `repolens graph map` | Dependency outline, package rollup, and communities. A review does not write that map |
| `repolens badge` | Write the offline `RepoLens \| audited` pill. No network |
| `repolens tui` | Browse P1, P2, and P3 in the terminal. Opening it does not change exit code 1 |

What is checked, and how to turn a rule off: [rules.md](https://github.com/vksvicky/RepoLens/blob/main/docs/rules.md).
Every checklist question, the architecture and sequence diagrams, model call budgets, and where your code goes for each provider: [how-repolens-works.md](https://github.com/vksvicky/RepoLens/blob/main/docs/how-repolens-works.md).

## A review in one sitting

```bash
repolens init --provider ollama    # or openai, anthropic, deepseek, none
repolens setup --path ./my-app
repolens review --path ./my-app --dry-run
repolens plugins install all
repolens review --path ./my-app --scanners-only
repolens review --path ./my-app
```

Cloud, Ollama, or scanners-only: [setup-ai-and-scanners.md](https://github.com/vksvicky/RepoLens/blob/main/docs/setup-ai-and-scanners.md).

Remotes use the same `review` command:

```bash
repolens review --github owner/repo --ref main --dry-run
repolens review --bitbucket workspace/repo --ref main --dry-run
repolens review --hf org/model --dry-run
repolens review --git-url https://github.com/owner/repo.git --ref main --dry-run
```

Private remotes use `GITHUB_TOKEN`, `BITBUCKET_TOKEN`, or `HF_TOKEN`. Walkthrough for macOS, Linux, and Windows, including the interactive helper: [try it on your repo](https://github.com/vksvicky/RepoLens/blob/main/docs/try-on-your-repo.md#guided-review-interactive).

The report lands at `reports/gate_review_report_{mode}_YYYY-MM-DD_HHMM.md`.

## GitHub Action

```yaml
- uses: actions/checkout@v7
- uses: vksvicky/RepoLens@v1.3.1
  with:
    path: .
    run: auto
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}  # optional
```

`run: auto` always runs scanners, and calls a model only when a key is set. Jenkins, GitLab, Bitbucket, and the weekly audit are in [ci.md](https://github.com/vksvicky/RepoLens/blob/main/docs/ci.md).

## Documentation

| | |
|---|---|
| Try it, including the guided script | [try-on-your-repo.md](https://github.com/vksvicky/RepoLens/blob/main/docs/try-on-your-repo.md#guided-review-interactive) |
| Cloud, Ollama, scanners | [setup-ai-and-scanners.md](https://github.com/vksvicky/RepoLens/blob/main/docs/setup-ai-and-scanners.md) |
| FAQ | [faq.md](https://github.com/vksvicky/RepoLens/blob/main/docs/faq.md) |
| Rules | [rules.md](https://github.com/vksvicky/RepoLens/blob/main/docs/rules.md) |
| How it works | [how-repolens-works.md](https://github.com/vksvicky/RepoLens/blob/main/docs/how-repolens-works.md) |
| CI | [ci.md](https://github.com/vksvicky/RepoLens/blob/main/docs/ci.md) |
| Remotes | [remote-sources.md](https://github.com/vksvicky/RepoLens/blob/main/docs/remote-sources.md) |
| Scanners | [scanners.md](https://github.com/vksvicky/RepoLens/blob/main/docs/scanners.md) |
| Phase tracker | [phases.md](https://github.com/vksvicky/RepoLens/blob/main/docs/phases.md) |
| Playbooks | [security](https://github.com/vksvicky/RepoLens/blob/main/playbooks/security.md) · [architecture](https://github.com/vksvicky/RepoLens/blob/main/playbooks/architecture.md) |
| Contributing | [CONTRIBUTING.md](https://github.com/vksvicky/RepoLens/blob/main/docs/CONTRIBUTING.md) · [security reports](https://github.com/vksvicky/RepoLens/blob/main/docs/SECURITY.md) |

## Disclaimer

Findings can be wrong. You verify them before you act. A report is not a certification. The full text is in every Markdown report and in the [FAQ](https://github.com/vksvicky/RepoLens/blob/main/docs/faq.md#disclaimer-ai--llm-output).

## License

[MIT](https://github.com/vksvicky/RepoLens/blob/main/LICENSE).
