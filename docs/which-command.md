# Which RepoLens command to run

If you do not want to assemble flags yourself:

```bash
repolens which pr
repolens which --explain release
repolens which audit
```

| You type | You get |
| --- | --- |
| `pr` | `repolens review --preset pr --path .` — scanners only, no model |
| `changed` | `repolens review --preset changed --path .` — this change-set, with the model |
| `release` | `repolens review --preset release --path .` — full tree, architecture pass |
| `audit` or `m-and-a` | `repolens audit --path .` — release preset, plus ratchet and verify. The expanded command includes `--deep`. Slow Brain still packs at most `max_files` (default 200), which is not the whole tree. |
| `security` | `repolens sentinel --path .` — P1 only |
| `architecture` | `repolens architecture --path .` — P3 only |

`--explain` prints why those flags were chosen. `--json` prints `scenario`, `command`, and `why`. An unknown name exits 2 and lists the names above. The report's Provenance section then shows both the command you typed and the expanded flags that actually ran (for example `--preset release` becomes `--full --full-audit --deep --timeout 3600`).

- [Recommended commands](#recommended-commands)
- [Editor UI mockups](#editor-ui-mockups) — images + text sketches in this same document

## Recommended commands

### Plan vs Audit (vocabulary)

| Intent | Command | Notes |
| --- | --- | --- |
| **Init** (model) | `repolens init --provider ollama` | Writes `~/.config/repolens/config.toml`. Use `openai`, `anthropic`, `deepseek`, or `none`. If that file already exists, init asks whether to override and shows the current answers. Skip this for `--scanners-only` and `--dry-run`. |
| **Setup** (project skips) | `repolens setup --path .` | Writes `.repolens.toml` `[deep] skip_paths` for editor and vendor trees. Edit the file to change the list. Setup also reports whether `docs/PRODUCT.md`, `docs/DESIGN.md`, and `docs/THREAT_MODEL.md` exist. A missing file is a note. Setup does not create it. A review sends a short excerpt of the files that exist to the model. |
| **Review** | `repolens review --path .` | Full P1, P2, and P3 report after `init` and `setup`. The terminal summary is Release gate, the three audit lines (`4/27 checks done`), Checklist & tools, Scope, and Duration. The Markdown and HTML report use the same count in the AI audit line and the Checks done column. |
| **Plan** (recon) | `repolens plan --path .` | Inventory + Slow Brain pack forecast + chars estimate. **No LLM.** Optional `--role-packs` / `--no-role-packs`. |
| **Plan** (scanners) | `repolens review --path . --scanners-only …` | Scanners without Slow Brain. |
| **Preset** | `repolens review --preset pr\|changed\|release` | `pr` = scanners-only (zero LLM/Ollama); `changed` = `--git-diff auto --deep`; `release` = `--full --full-audit --deep`. Explicit flags override. **`pr` is not a CI gate** — no `--fail-on` / `--ci` unless you add them; use `--ci --fail-on HIGH` for PR fail behavior. |
| **Audit** (one command) | `repolens audit …` | Alias for release due-diligence: scanners + Fast Brain + Slow Brain + `--full-audit` + `--ratchet` + `--verify-findings` + Markdown out. Same as `review --preset release` with ratchet/verify on. |
| **Audit** (flags) | `repolens review --preset release …` | Same kit without the `audit` alias. |
| **Evidence pack** (data room) | `repolens export REPORT.md --evidence-pack` | Timestamped zip: audit Markdown (+ PDF if pandoc), findings JSON/SARIF, SBOM when present, `provenance.json`. |
| **Due diligence** | `repolens export REPORT.md --due-diligence` | The evidence-pack members plus secret, CVE, IaC, and cycle lists. A missing list is named. Not a rename of `--evidence-pack`. |
| **Executive summary** (board) | `repolens export REPORT.md --executive-summary` | 2-page MD/HTML: traffic lights + top Critical/High + attestation. Gate ≠ “% secure”. |
| **Gate report HTML** | `repolens export REPORT.md --report-html report.html` | One self-contained page for the full P1–P3 report. No pandoc and no network. Not the board summary, and not `repolens view`. |
| **Audit diff** (client update) | `repolens diff-audit A.json B.json --format md --out diff.md` | Closed findings · New regressions · Debt drift (cyclicity + complexity). |
| **Fix** (grounded patch) | `repolens fix <fingerprint> --patch` | Unified diff. A `# Before` / `# After` example is used when present. A Fast Brain `http://` URL, weak TLS token, or missing gitignore name still gets a diff with no example. The file stays unchanged. `--interactive --yes` applies one file. Refuses multi-file loops. |
| **Blast radius** | `repolens blast-radius pkg/core.py` | Transitive consumers + % of graph + boundary violations + test density (`--json`). |
| **What breaks** | `repolens breaks` | Files that import this change, files that usually change with it and are missing, and tests that import it. `--format json`. |
| **View** (local UI) | `repolens view report.json --no-open` | Filterable HTML + expandable remediation + cycle SVG; optional `--serve`. |
| **Portfolio** (batch) | `repolens portfolio --paths-file repos.txt --out portfolio-reports/` | Fast Brain+scanners per repo (Slow Brain off by default); soft-fail; `index.md`. Exit 0 all ok / 1 some failed / 2 setup. |
| **Compliance overlays** | `[packs] overlays = ["fintech"]` (or `healthtech`) | Opt-in domain checklists + light heuristics. **Not** PCI/HIPAA certification. |
| **Docker CI image** | `ghcr.io/vksvicky/repolens` | Slim image with pinned scanners — see [docker.md](./docker.md). Local `pipx` remains primary. |
| Inventory only | `repolens review --dry-run` | **Protected** semantics — inventory dump; do not overload with forecast/scanners. |

**Reading the report, not running commands?** [for-everyone.md](./for-everyone.md).

See [compare.md](./compare.md) for “we audit, they edit” vs coding-agent harnesses.

### 1. Full combined result (use this)

One command for **scanners + clean code + cycles + full-tree model write-up** (security, reliability, architecture). This is the dogfood command used on RepoLens today. From a `main` checkout:

```bash
./scripts/selfdog-review.sh
```

With no arguments, that opens a numbered menu. Each row is the choice, a short description, and the command with its flags. Type `1` through `7`, or the name. `init` and `setup` are also names. `q` leaves the menu.

| Choice | What it runs |
| --- | --- |
| `init` | `repolens init`. Pass `--provider ollama` or another provider. If the user config already exists, init asks whether to override and shows the current answers. A model review also runs this when the user config is missing. |
| `setup` | `repolens setup --path` for the tree under review. Writes `.repolens.toml` skip paths, and reports missing product, design, and threat-model files. |
| `1` `full` | Security, Reliability, and Architecture. Init runs if the user config is missing. Setup writes skip paths first. The model sees the git change set. Scanners honor the skip list. With no change set, the model sees the whole tree. |
| `2` `html [report.md]` | HTML only. Omit the file to use the newest run in `reports/selfdog-deep/`. |
| `3` `changed` | Security only, on the git change set. Init runs if the user config is missing. Setup writes skip paths first. Reliability and Architecture are not sent to the model. |
| `4` `short` | Security only. Init runs if the user config is missing. Setup writes skip paths first. Markdown and JSON. No scanners unless you add them. |
| `5` `fast` | Scanners only, then HTML. Setup writes skip paths first. No model. |
| `6` `explain [report.md]` | HTML for that report. Each issue shows the current code beside the recommended change. No model. |
| `7` `whole` | Security, Reliability, and Architecture on the whole tree, then HTML. Init runs if the user config is missing. Setup writes skip paths first. Often an hour or more. This is the command written out below. |

`./scripts/selfdog-review.sh full` runs `repolens init` when the user config is missing, then `repolens setup`, then reviews Security, Reliability, and Architecture. The model sees the git change set when one exists. That same change set fills a What breaks section: callers, files that usually change with it and are missing, and tests that import it. There is no extra selfdog flag. `whole`, and `full` when the tree has no change set, leave that section out. `./scripts/selfdog-review.sh whole` reviews those three bands on the whole tree. The terminal prints the verdict once. The report files keep the longer readings. The script puts this checkout's `src` first on `PYTHONPATH`, so a dev install that points at another checkout still runs this tree. Set `TARGET` to review another tree. That report is written to `$TARGET/reports`. A review of this checkout stays in `reports/selfdog-deep`. Add `--dry-run` to count files and stop before init, setup, scanners, the model, and the HTML file. Any extra flag after the choice is passed through to the review.

The review already wrote Markdown and JSON. To make the full gate page for an older run, name that file. The stamp in the name is the run. Both the `.md` and the `.json` must be present.

```bash
repolens export reports/selfdog-deep/gate_review_report_review_YYYY-MM-DD_HHMM.md \
  --report-html reports/selfdog-deep/gate_review_report_review_YYYY-MM-DD_HHMM.html
```

`--report-html` stands alone. Do not add `--evidence-pack`, `--executive-summary`, `--pdf`, `--gitlab-codequality`, or `--bitbucket-insights` on that command. Add `--explain` on that same command to put the current code beside the recommended change. That step does not call the model. The page is not added to the evidence zip. The board summary and `repolens view` stay as they are.

The whole-tree command, written out:

```bash
repolens review \
  --path . \
  --out reports/selfdog-deep \
  --full \
  --full-audit \
  --deep \
  --scanners gitleaks,semgrep,osv,trivy,checkov \
  --model qwen2.5-coder:32b \
  --timeout 7200
```

| Flag | What it does |
| --- | --- |
| `--path .` | This checkout. `TARGET=/path ./scripts/selfdog-review.sh` reviews that path instead. |
| `--out reports/selfdog-deep` | Markdown report directory in this checkout. |
| `--full` | The model sees the whole tree, up to the file cap, not only the git change-set. |
| `--full-audit` | Extended theme questions as well as the core set. |
| `--deep` | Three Slow Brain passes: security, then reliability, then architecture. |
| `--scanners gitleaks,semgrep,osv,trivy,checkov` | The closed scanner list. Fast Brain runs at the same time. Supply chain starts after those scanners return. |
| `--model qwen2.5-coder:32b` | Local Ollama model for this run. |
| `--timeout 7200` | Longest one model pass may run, in seconds. Finished passes are kept. |
| `--verbose` | Extra detail under the phase lines. The menu commands leave this off. Add it after the choice when you want that detail. |

The report already records these. You do not add a flag for them.

| In the report | Where | Meaning |
| --- | --- | --- |
| Python process peak RSS | Provenance | Memory of this Python process. Not the Ollama model. |
| Scanner time | Automated scanners | One line of `tool Ns` for each scanner that ran. |
| Pass queue, first token, generation, chars/s | Provenance, one line per live pass | A resumed pass names itself and leaves the times empty. |
| DSPy instruction digest | Provenance, one line per pass that loaded a file | Absent when `[deep] dspy_program` is unset. This script leaves it unset, so the stock sentence is used. |
| 32b notice | The terminal, before the model | Printed when this machine has under 24 GiB and the model id contains `32b`. The run continues. |

Two settings stay in the user config. The script does not turn them on. A project `.repolens.toml` cannot set `dspy_program` unless the review was started with `--trust-project-config`.

```toml
[model]
# Unset means no ceiling. The 32b notice still prints on a small machine.
# memory_ceiling_mb = 24576
# memory_abort = false

[deep]
# One compiled file, or a directory of p1.json, p2.json, p3.json, and coverage.json.
# Empty keeps the stock sentence. A review does not import DSPy.
# dspy_program = ""
```

| You get | You do not get yet |
| --- | --- |
| Scanner findings (secrets, vulns, risky patterns) | Graph query CLI (`graph deps`, `would-cycle`) |
| Clean-code measurements (long files, duplicates, complexity) | Break-up preview with `--omit-edge` |
| Import-cycle findings and complexity hotspots | Duplicate side-by-side as its own command |
| Model write-up for security, reliability, and architecture (`--full` packs the whole tree; `--full-audit` adds Review questions; `--deep` runs multi-pass) | Git change-hotspots CLI |
| Markdown report under `--out` | Extra baseline fields beyond cycle-debt |

**Optional flags on the same command** (add any you need):

| Flag | Adds |
| --- | --- |
| `--sarif` | A `.sarif` file next to the Markdown |
| `--import-sarif <path>` | Merge external SARIF (ESLint, CodeQL, Sonar, Nuclei, ZAP, AppCheck NG, …) into the same report; repeat the flag for multiple files. RepoLens does not run Nuclei, ZAP, or AppCheck NG. Recipes: [ci.md](./ci.md#companion-recipes-sonar--qodana--brakeman--pmd--bearer--nuclei--zap) |
| `--fail-on HIGH` | Exit 1 when a confirmed finding is at that severity or above |
| `--changed-only` | With `--fail-on`, exit 1 only when that finding's file is in the git change-set (`diffStatus` is `new`). A finding on any other file stays in the report. The rule is the file, not the line |
| `--require-sarif-import` | Fail (exit 2) if any `--import-sarif` path is missing or unreadable (default: soft-fail and continue) |
| `--ratchet` | Fail if cycle-debt rose (needs `repolens baseline set --path .` once first) |
| `--format both` | Markdown and JSON reports in one run |
| `--git-diff auto` | PR / change-set Slow Brain: model packs the git diff only (scanners still see the tree, except skip paths). **Cannot combine with `--full`** — drop `--full` when you use this; it is usually much faster than packing the whole tree |

**Time:** often an hour or more on local `qwen2.5-coder:32b`. `--timeout 7200` is the longest one model pass may run. If text is still arriving at that limit, the pass stops and finished passes are kept.

If another local review is running, RepoLens queues automatically and yields between passes. Completed passes (P1, P2, P3) are cached on disk. Ctrl+C keeps those passes. The next `repolens review` (resume is on by default) skips a saved pass when the packed files, model, and prompt templates still match, and says so: `16 of 48 file checks done (33%). 32 files still to go.` A pass cancelled mid-write is not kept, so that pass starts again. If the file list changed, the line says the saved pass does not match and runs again. After a kill or Ctrl+C, run `repolens journal --path .` for a post-mortem (which pass finished, queue wait vs inference, resume hint). That output is an honesty metric, not a Metis token-cut percentage.

**PR / change-set variant** (faster Slow Brain; no `--full`):

```bash
repolens review \
  --path . \
  --out reports/selfdog-deep \
  --full-audit \
  --deep \
  --deep-passes 1 \
  --git-diff auto \
  --scanners gitleaks,semgrep,osv,trivy,checkov \
  --model qwen2.5-coder:32b \
  --timeout 1800 \
  --verbose
```

### 2. Shorter model pass (Markdown + JSON)

Same review shape, but **one deep pass** and both output formats. Useful when you want the combined story without a long multi-pass wait. Omit `--full` / scanners unless you add them — this line is the lighter model-first variant.

```bash
repolens review \
  --path . \
  --out ./reports/selfdog-deep \
  --full-audit \
  --deep \
  --deep-passes 1 \
  --model qwen2.5-coder:32b \
  --verbose \
  --timeout 3600 \
  --format both
```

To get scanners on this shorter run as well, add the same `--scanners …` line (and `--full` if you want the whole tree packed for the model).

### 3. Fast path (no model)

Scanners and measurements only — minutes, no model write-up.

```bash
repolens review \
  --path . \
  --out reports/selfdog-deep \
  --scanners-only \
  --scanners gitleaks,semgrep,osv,trivy,checkov \
  --sarif \
  --verbose
```

### 4. Ingest external SARIF (ESLint, CodeQL, Sonar, …)

**Now.** Merge enterprise / companion SAST into a RepoLens fast or deep review. Works on command 1, 2, or 3 — `--import-sarif` is not scanners-only-only.

```bash
# Fast path: external SARIF alongside RepoLens scanners
repolens review \
  --path . \
  --out reports/selfdog-deep \
  --scanners-only \
  --scanners gitleaks,semgrep,osv,trivy,checkov \
  --import-sarif /path/to/eslint.sarif \
  --import-sarif /path/to/codeql.sarif \
  --require-sarif-import \
  --verbose
```

Add the same `--import-sarif` / `--require-sarif-import` lines to command 1 when you want those findings in the deep combined report. Nuclei, OWASP ZAP, and AppCheck NG are the same import. RepoLens does not run them. Details: [ci.md — Import external SARIF](./ci.md#import-external-sarif-companion-gate).

---

## Editor UI mockups

UI mockups for a first Visual Studio Code / Cursor plugin. Findings are fictional so the layout is clear — not a screenshot of a current run. Images live under [`docs/assets/which-command/`](./assets/which-command/) and are shown inline below (open Markdown preview if your editor shows the source only).

### Problems list after save

![RepoLens Problems panel in the editor](assets/which-command/which-command-ide-problems.png)

The yellow row is a warning. The red row fails a gate. Clicking either one opens the file at that line. Status bar cyclicity / queue progress is **target plugin** UI (CLI queue progress is in the terminal today).

<details>
<summary>Text sketch</summary>

```text
┌ RepoLens ─┬─ src/repolens/pipeline/run_collect.py ─────────────┬─ problems ─┐
│           │  318  from repolens.graph import analyse_python   │            │
│  Explorer │  319  gres = analyse_python_graph(...)            │ 2          │
│  Search   │  320                                              │            │
│  Source   │                                                   │ RepoLens   │
│  Run      │                                                   │  error     │
│           │                                                   │  arch.import_cycle  run_collect.py:319
│           │                                                   │  Cycle of 4 modules. Cyclicity 16.
│           │                                                   │  warning   │
│           │                                                   │  quality.complexity   run_collect.py:258
│           │                                                   │  `_run_fast_brain_phase`: Cognitive 28, Cyclomatic 22.
│           │                                                   │            │
├───────────┴───────────────────────────────────────────────────┴────────────┤
│ RepoLens  cyclicity 12 · baseline 12 · OK          Ln 319  Col 4   Python  │
└────────────────────────────────────────────────────────────────────────────┘
```

</details>

### Code actions (lightbulb)

![RepoLens code-action menu](assets/which-command/which-command-code-actions.png)

Only “Explain” and “Run full review” exist today. “Show suggested fix”, “Ignore”, “Why this cycle”, and “Compare duplicate” are future plugin/CLI features waiting on the commands in the table below.

<details>
<summary>Text sketch</summary>

```text
┌──────────────────────────────────────────────┐
│ RepoLens                                     │
│    Show suggested fix (code example)         │  (future)
│    Explain this finding                      │  (now: repolens explain)
│    Why this cycle (break-up preview)         │  (future)
│    Ignore this finding…                      │  (CLI now: feedback down; plugin later)
│    Compare duplicate in diff view            │  (future)
└──────────────────────────────────────────────┘
```

</details>

### Command Palette

Same list in Zed (command palette) and IntelliJ (Find Action). Tags match the plugin table below.

```text
> RepoLens:
    RepoLens: Check                              (future: check --format sarif; today: scanners-only --sarif)
    RepoLens: Review Change-Set (--git-diff)     (now: CLI command 1 PR variant / --git-diff auto)
    RepoLens: Run full review                    (now: recommended command 1)
    RepoLens: Open Latest Audit Report           (future plugin; today: open reports/… Markdown)
    RepoLens: Show dependencies of this file     (future)
    RepoLens: Would this import cycle?           (future)
```

### Side panel for a cycle

![Cycle break-up side panel](assets/which-command/which-command-cycle-panel.png)

“Preview cut” re-runs the break-up command with `--omit-edge` and only refreshes the numbers. It does not change the source file.

<details>
<summary>Text sketch</summary>

```text
┌ CYCLE  src/repolens/pipeline ─────────────────────────┐
│ 4 modules · cyclicity 16                              │
│                                                       │
│ Candidate cuts                                        │
│   run_route → run_collect          weight 2        │
│  (•) run_collect → run_finish         weight 1        │
│                                                       │
│  If those edges are omitted: cyclicity 0              │
│  [ Preview cut ]   [ Open the import ]                │
│                                                       │
│  Preview does not edit the file.                      │
└───────────────────────────────────────────────────────┘
```

</details>

### Dependencies

![Dependencies side panel](assets/which-command/which-command-deps-panel.png)

A list, not a drawing. Each row opens the other file at the import line.

<details>
<summary>Text sketch</summary>

```text
┌ DEPENDENCIES  run_collect.py ─────────────────────────┐
│ Imports                                               │
│   repolens.graph.build            build.py:40         │
│   repolens.complexity.runner      runner.py:12        │
│ Imported by                                           │
│   repolens.pipeline.run           run.py:88           │
└───────────────────────────────────────────────────────┘
```

</details>

### Duplicates

![Duplicate compare in split editor](assets/which-command/which-command-duplicates-diff.png)

The plugin asks for the two line ranges, then opens the editor’s normal diff. RepoLens does not draw its own compare window.

<details>
<summary>Text sketch</summary>

```text
┌ src/repolens/report.py          │ src/repolens/report_metrics.py ┐
│ 40  def suppression_suffix(     │ 18  def suppression_suffix(     │
│ 41      issue: Issue,           │ 19      issue: Issue,           │
│ 42  ) -> str:                   │ 20  ) -> str:                   │
└─────────────────────────────────┴─────────────────────────────────┘
```

</details>

**IntelliJ.** The same Problems rows sit in the Problems tool window. The cycle list sits in a tool window named RepoLens. The status bar uses the same “cyclicity 12 · baseline 12” text.

**Zed.** Diagnostics appear in the usual diagnostic list. The cycle list and the dependency list are a single buffer or panel. The buttons stay “Preview cut” and “Open the import”.

**What save will not do.** Saving a file will not start `qwen2.5-coder:32b`. That model stays on “RepoLens: Run full review” — recommended command 1 at the top of this page.

### What the plugin can call

A plugin would not embed a second scanner. It would run the CLI and show the results in the editor. **Save** runs the fast check only. The hour-long review stays a command you start yourself.

| You do this | The plugin runs | When it becomes real |
| --- | --- | --- |
| Save a file, or “RepoLens: Check” | `repolens check --path <project> --format sarif` | **Now** in `editors/vscode/` (unpacked). CLI also. |
| Click the status bar | `repolens check --path <project> --diff` | **Now** as CLI and in `editors/vscode/` status bar. Needs `baseline set` once. |
| “Review Change-Set” | Recommended command 1 PR variant (`--git-diff auto`, no `--full`) | **Now** as CLI. Plugin command palette entry is future. |
| “Open Latest Audit Report” | Open newest `gate_review_report_*.md` under `--out` | Future plugin. Today: open the Markdown path from the CLI summary. |
| “Show dependencies” | `repolens graph deps` / `dependents` | **Now** in `editors/vscode/` (Python file open). CLI too. |
| “Show the repository map” | `repolens graph map` | **Now** as CLI. A review does not write that map. |
| “Would this import cycle?” | `repolens graph would-cycle` | **Now** in `editors/vscode/`. |
| Code action “Why this cycle” | `repolens graph breakup --format json` | **Now** in `editors/vscode/`. |
| Button “Preview cut” | `repolens graph breakup --omit-edge …` | **Now** in `editors/vscode/`. |
| Code action “Compare duplicate” | `repolens duplicates --file … --format json` | **Now** in `editors/vscode/`. |
| Code action “Show suggested fix” | Renders finding's `codeExample` or model diff | Not built. Today: `repolens explain <fingerprint>`. |
| Code action “Ignore” | `repolens ignore add --id …` | **Now** in `editors/vscode/`. |
| Code action “Explain” | `repolens explain <fingerprint>` | **Now** in `editors/vscode/` and CLI. |
| “Run full review” | Copies the CLI command; you paste it in a terminal | **Now.** Save does not start it. |

## What “covered” means

| Topic | Covered when the result contains |
| --- | --- |
| Security | Secrets, known vulnerable libraries, insecure patterns, and (if a model ran) a security write-up |
| Architecture | Import cycles, and either boundary rules or a model write-up of structure |
| Clean code | Very long files, repeated code, and functions that are hard to follow (complexity) |
| SARIF file | A `.sarif` file next to the report, for GitHub or another tool to read |
| Imported SARIF | External findings (ESLint, CodeQL, Sonar, Nuclei, ZAP, AppCheck NG, …) merged into the same report via `--import-sarif`. RepoLens does not run Nuclei, ZAP, or AppCheck NG |
| Graph queries | A command that lists what a module imports, and what imports it. `repolens graph map` prints the outline. A review does not write that map. The module census names a module nothing else imports. That line is not a finding |
| Break-up preview | A list of imports you could remove to untangle a cycle, plus a preview that does not edit your files (`--omit-edge`) |
| Duplicate spans | Two line ranges you can open side by side |
| Ignore | A way to record “leave this finding” so the next run stays quiet |
| Complexity hotspots | The shortest list of the hardest functions. The file cell says `imported by N` when the import graph measured how many other modules import that file. A confirmed P1 or P2 issue lists that function's callers and callees |
| Git hotspots | Files that change most often in git history |
| Extra baseline | A saved snapshot of more than cycle-debt, so the build fails when those numbers get worse |

---

## Other commands (by job)

Every example is this repository, run from the RepoLens folder. A command you can run today is marked **now**. A command from the Sonargraph comparison that is not implemented yet is marked **not built**. Do not paste a **not built** row into a terminal.

### See the project, change nothing

| Command | What it does | Example |
| --- | --- | --- |
| `repolens review --dry-run` | **Now.** File count only. No scanners, no model, no findings. | `repolens review --path . --out reports/selfdog-deep --dry-run` |
| `repolens badge` | **Now.** Writes the packaged 130×20 `RepoLens \| audited` pill. No network. | `repolens badge --out repolens-badge.svg` |
| `repolens tui` | **Now.** Lists P1, then P2, then P3. `o` opens the file and line. `s` appends `.repolens-ignore`. Exit 0. On Windows, exit 2. | `repolens tui "$TARGET/reports/gate_review_report_review.json" --path "$TARGET"` |

### Security-focused or architecture-focused model runs

| Command | What it does | Example |
| --- | --- | --- |
| `repolens sentinel --deep` | **Now.** Security write-up (not the full reliability/architecture pass). | `repolens sentinel --path . --out reports/selfdog-deep --deep --scanners gitleaks,semgrep,osv,trivy,checkov --model qwen2.5-coder:32b --timeout 7200 --verbose` |
| `repolens architecture --deep` | **Now.** Structure write-up. Not the same as `check architecture` (rules file, no model). | `repolens architecture --path . --out reports/selfdog-deep --deep --model qwen2.5-coder:32b --timeout 7200 --verbose` |
| `repolens review --git-diff auto --deep` | **Now.** Model packs the git change-set (not `--full`); scanners still see the tree, except skip paths. Same idea as the PR variant under command 1. | `repolens review --path . --out reports/selfdog-deep --git-diff auto --deep --deep-passes 1 --scanners gitleaks,semgrep,osv,trivy,checkov --model qwen2.5-coder:32b --timeout 1800 --verbose` |
| `repolens review --import-sarif …` | **Now.** Merge external SARIF into the report. See [command 4](#4-ingest-external-sarif-eslint-codeql-sonar-). | `repolens review --path . --out reports/selfdog-deep --scanners-only --import-sarif /path/to/eslint.sarif --require-sarif-import` |
| `repolens review --ci --fail-on HIGH` | **Now.** PR gate: model only when something already looks High/Critical. | `repolens review --path . --out reports/selfdog-deep --ci --deep --fail-on HIGH --quiet` |

### Architecture rules and cycle-debt

| Command | What it does | Example |
| --- | --- | --- |
| `repolens baseline set` / `show` | **Now.** Save or print cycle-debt in `.repolens/baseline.json`. | `repolens baseline set --path .` |
| `repolens check --diff` | **Now.** Fail if cycle-debt grew. No scanners, no model. | `repolens check --diff --require-baseline --path .` |
| `repolens hotspots --since 6.months` | **Now.** Files that change most in git (not function complexity). | `repolens hotspots --path . --since 6.months --format json` |
| `repolens breaks` | **Now.** What this change reaches: callers, missing companions, and tests. No scanners and no model. | `repolens breaks --path . --format json` |
| `repolens check architecture` | **Now, when a rules file exists.** Boundary violations + candidate cuts as text. This checkout has no rules file until you add one. | `repolens check architecture --path .` |

### Compare two runs without a model

| Command | What it does | Example |
| --- | --- | --- |
| `scripts/repolens_benchmark.py --arm ci` | **Now.** Checkout script, not a `repolens` command. Scanners and Fast Brain on `tests/fixtures/benchmark/`. Token totals are zero. No API key. | `./.venv/bin/python scripts/repolens_benchmark.py --path tests/fixtures/benchmark --arm ci --label ci` |
| `scripts/repolens_benchmark.py --summary` | **Now.** Table from two JSON rows. A missing count stays `missing`. | `./.venv/bin/python scripts/repolens_benchmark.py --summary docs/benchmarks/before.json docs/benchmarks/after.json` |

`--arm local` requires Ollama. `--arm byok` requires a key provider and refuses Ollama. Both stop before a model call until the row writer lands. Details: [benchmark.md](./benchmark.md).

### After you have a report

| Command | What it does | Example |
| --- | --- | --- |
| `repolens explain <fingerprint>` | **Now.** Plain-language note for one finding. | `repolens explain <fingerprint> --path . --out reports/selfdog-deep --verbose` |
| `repolens verify <fingerprint>` | **Now.** Re-check one confirmed Fast Brain finding on that file. No model and no scanner. This is not `--verify-findings`. A review note, a `(runtime)` URL, a scanner finding, and a check that spans multiple files exit 2. | `repolens verify <fingerprint> --path . --out reports/selfdog-deep` |
| `repolens feedback down <fingerprint>` | **Now.** Ignore for the next gate counts. | `repolens feedback down <fingerprint> --reason wont_fix --note "accepted for now" --path .` |
| `repolens feedback list` | **Now.** List ignore rows. | `repolens feedback list --path .` |
| `repolens pr-summary <report.json>` | **Now.** Short Critical/High fix list from an existing JSON report. | `repolens pr-summary reports/selfdog-deep/<report>.json` |

---

## Not built yet

| Future command | What it would do | Nearest command that exists |
| --- | --- | --- |
| Native Zed / IntelliJ plugins | In-IDE Problems without copy-paste | `editors/zed/README.md` and `editors/intellij/README.md` (External Tools / tasks) |
| Custom graph canvas | Draw modules as a widget | `repolens graph edges --format json` → editor Markdown preview |

---

