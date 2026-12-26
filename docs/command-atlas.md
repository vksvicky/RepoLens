# RepoLens command atlas (holy grail)

One place for **install → run this → expect that → if odd, fix it**, with rough timings.
Deep guides stay linked; this page is the map.

| Need | Go here |
|------|---------|
| Paths / OS install detail | [try-on-your-repo.md](./try-on-your-repo.md) |
| Cloud vs Ollama vs scanners-only | [setup-ai-and-scanners.md](./setup-ai-and-scanners.md) |
| **Fast Brain vs Slow Brain** (which flags, what to expect) | [§ Fast Brain vs Slow Brain](#fast-brain-vs-slow-brain-commands--examples) |
| **Python import graph** (cycles, CI fail-on) | [§ Import graph (Python, G1)](#import-graph-python-g1) |
| **Cyclicity ratchet** (baseline, Rule 1) | [§ Import graph ratchet (G2)](#import-graph-ratchet-python-g2) |
| **Architecture DSL** (boundaries, FAS candidates) | [§ Architecture DSL (G4)](#architecture-dsl-g4) |
| **MCP graph tools** | [mcp.md](./mcp.md) · [§ MCP graph tools (G3)](#mcp-graph-tools-g3) |
| Scanner plugins | [scanners.md](./scanners.md) |
| CI / GitHub Action | [ci.md](./ci.md) |
| Domain packs detail | [packs.md](./packs.md) · [packs-quickcheck.md](./packs-quickcheck.md) |
| Suppressions / rules | [rules.md](./rules.md) |
| FAQ | [faq.md](./faq.md) · [finding fields](./faq.md#what-do-finding-fields-mean) |

**How to read this page**

- Tables are **Command / Recipe → Expect → Example**. Copy the **Example** column; swap `TARGET` for your repo path.
- Progress lines (`→ …`) show by default; **`-v`** adds detail; **`-q`** is quiet (CI).
- Exit codes (typical): **0** ok · **1** `--fail-on` and/or **ratchet breach** · **2** usage/config/missing baseline (`check --require-baseline`) or `--require-scanners` · **3** clone/source failure or **graph analysis failed/skipped** on `baseline` / `check --diff`.
- Durations are **order-of-magnitude**, not SLAs (disk, cold Semgrep cache, network, model size all move the needle).

---

## 1) Install

### From a RepoLens clone (dogfood / contributors)

| OS | Commands |
|----|----------|
| macOS | `cd /Users/[username]/Development/RepoLens` → `python3 -m venv .venv` → `source .venv/bin/activate` → `pip install -e ".[dev]"` |
| Linux | Same with `/home/[username]/Development/RepoLens` |
| Windows (PowerShell) | `cd C:\Users\[username]\Development\RepoLens` → `py -3.11 -m venv .venv` → `.\.venv\Scripts\Activate.ps1` → `pip install -e ".[dev]"` |

Optional Semgrep via pip: `pip install -e ".[dev,scanners]"`. What extras mean: [install-extras.md](./install-extras.md).

### First checks

| Command | Expect | Example |
|---------|--------|---------|
| `repolens version` | Version string (e.g. `1.3.1`) | `repolens version` |
| `repolens --help` | Command list including `init`, `setup`, `review`, `sentinel`, `plugins`, `packs`, … | `repolens --help` |

### Configure once (only if you want LLM narrative)

| Goal | Expect | Example |
|------|--------|---------|
| Local Ollama | Writes `~/.config/repolens/config.toml` | `repolens init --provider ollama` |
| Pin a model | Same config; a later `init` asks before overwrite | `repolens init --provider ollama --model qwen2.5-coder:32b` |
| Cloud BYOK | Config file; key stays in env, not in git | `repolens init --provider openai` then `export OPENAI_API_KEY=…` |
| Scanners / dry-run only | No model required | Skip `init`; use `--scanners-only` / `--dry-run` |

### Install scanner plugins (once per machine)

| Command | Expect | Example |
|---------|--------|---------|
| `repolens plugins install all --yes` | Downloads pinned tools under `~/.cache/repolens/tools/` | `repolens plugins install all --yes` |
| `repolens plugins status` | Table: tool → available / missing | `repolens plugins status` |

Platform notes: [scanners.md](./scanners.md). Windows plugin matrix is thinner — dry-run + LLM still work.

### Point at a target repo

```bash
# bash/zsh — no spaces around =
TARGET=/Users/[username]/Development/[your-project]
repolens init --provider ollama    # skip for --scanners-only
repolens setup --path "$TARGET"
repolens review --path "$TARGET" --out "$TARGET/reports"
```

Remotes: `--github OWNER/REPO`, `--bitbucket WORKSPACE/REPO`, `--hf …`, `--git-url` — see [remote-sources.md](./remote-sources.md).

---

## 2) Start here (setup commands)

| Command | Expect | Example |
|---------|--------|---------|
| `repolens version` | Prints version | `repolens version` |
| `repolens init --provider …` | Creates user config; a later run asks before overwrite | `repolens init --provider ollama` |
| `repolens setup` | Writes project `.repolens.toml` skip paths, and reports missing product, design, and threat-model files. A later review sends a short excerpt of those files to the model | `repolens setup --path .` |
| `repolens review --path …` | Writes the P1–P3 report | `repolens review --path .` |
| `repolens plugins status` / `list` | Availability table | `repolens plugins status` |
| `repolens plugins install …` | Install messages; re-run `status` | `repolens plugins install gitleaks --yes` |

---

## 3) Review family

`review` = full P1→P2→P3 · `sentinel` = security P1 · `architecture` = architecture / readiness.  
Shared flags unless noted (`--full-audit` is mainly on `review`).

Set once in the shell: `TARGET=/Users/[username]/Development/[your-project]`

### Recipes → what you should see

| Recipe | Expect | Example |
|--------|--------|---------|
| Dry-run inventory | Inventory only; **no** scanners/LLM | `repolens review --path "$TARGET" --out "$TARGET/reports" --dry-run` |
| Scanners-only | Summary + MD/JSON; Fast Brain heuristics | `repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only` |
| Scanners-only verbose | Extra `·` detail (scanners, SBOM, packs) | `repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only -v` |
| **Preset** | `pr` = scanners-only (no LLM/Ollama); `changed` = `--git-diff auto --deep`; `release` = `--full --full-audit --deep`. Does **not** set `--fail-on` or `--ci` — add explicitly for a PR gate. **CI default:** `--preset pr` (+ `--ci --fail-on HIGH` when gating). | `repolens review --path "$TARGET" --out "$TARGET/reports" --preset pr` |
| **`audit` alias** | One-command due-diligence (= `--preset release` + `--ratchet` + verify + Markdown) | `repolens audit --path "$TARGET" --out "$TARGET/reports"` |
| CI gate (**fair Two-Lane demo**) | Triage; **`Two-Lane:`** headline; often **`LLM bypassed…`** when clean | `repolens review --path "$TARGET" --out "$TARGET/reports" --ci --fail-on HIGH -q` |
| Changed-file gate | `--changed-only` with `--fail-on`: exit 1 only for a finding whose file is in the git change-set. Other findings stay in the report. The rule is the file, not the line | `repolens review --path "$TARGET" --out "$TARGET/reports" --git-diff auto --changed-only --fail-on HIGH` |
| Adaptive deep (no `--full`) | Fast Brain ≈ tree; Slow Brain ≈ adaptive pack — check headline | `repolens review --path "$TARGET" --out "$TARGET/reports" --deep --verbose --timeout 3600` |
| Force full Slow Brain pack (slow — not a speed demo) | Full LLM inventory; often **≥1 h** on local 32B | `repolens review --path "$TARGET" --out "$TARGET/reports" --full --deep --verbose --timeout 3600` |
| Single-shot LLM | Faster, thinner coverage | `repolens review --path "$TARGET" --out "$TARGET/reports" --no-deep` |
| Deep P1-only iteration | Cap deep bands | `repolens review --path "$TARGET" --out "$TARGET/reports" --deep --deep-passes 1 --timeout 1800` |
| Fingerprint changed pack | Adaptive SQLite delta (not git) | `repolens review --path "$TARGET" --out "$TARGET/reports" --changed` |
| Git change-set Slow Brain | Restrict LLM pack to `git` delta | `repolens review --path "$TARGET" --out "$TARGET/reports" --git-diff auto --deep --deep-passes 1 --timeout 1800` |
| Domain pack | Pack heuristics in `-v` detail | `repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only --pack azure-sentinel -v` |
| SARIF export | Also writes anchored SARIF (outbound) | `repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only --sarif` |
| SARIF import (companion gate) | Merges CodeQL, Sonar, or ESLint SARIF, and Nuclei, ZAP, or AppCheck NG when that tool already wrote a file. Recipes are in ci.md. **Automated scanners** lists `sarif:<tool>`; no LLM | `repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only --import-sarif "$TARGET/codeql.sarif" --fail-on HIGH` |
| Verify Criticals | Location re-check (non-fatal) | `repolens review --path "$TARGET" --out "$TARGET/reports" --verify-findings` |
| Sentinel (P1) | Security-focused report name | `repolens sentinel --path "$TARGET" --out "$TARGET/reports" --scanners-only` |
| Architecture | Architecture playbook path | `repolens architecture --path "$TARGET" --out "$TARGET/reports" --dry-run` |

### Review progress lines (common)

| Line pattern | Meaning | Example (from a real run) |
|--------------|---------|---------------------------|
| Fast brain inventory | Lane 1 file set for heuristics (default cap 10k) | `→ Fast brain inventory: 286 matched file(s)` |
| Slow brain LLM pool | Lane 2 sample when Fast &gt; LLM cap | `· Slow brain LLM pool: top 200 by priority (general.max_files=200)…` |
| Fast brain heuristics | Parallel deterministic lane | `→ Fast brain: heuristics on 286 file(s) (workers=8)…` |
| Dropped from pack | Still on disk; out of fingerprint/LLM view | `· 12 dropped from inventory pack` |
| Removed from tree | Path gone / not a file anymore | `Cache: +0 added, ~2 changed, -1 removed from tree` |
| Scanners finished | Deterministic tools done | `→ Scanners: finished (0 finding(s), 3/3 ran)` |
| LLM bypassed | `--ci` / triage: no LLM spend | `→ LLM bypassed (scanners/heuristics clean at triage floor)` |
| LLM pack | Adaptive / triage file selection | `→ LLM pack: 200/200 file(s) (adaptive mode=full)` |
| Domain packs | Pack heuristics (`-v`) | `· Domain packs enabled: azure-sentinel` |
| Writing report | Artifacts landing | `→ Writing report → reports` |
| Summary metrics | Release gate, checks done per audit, checklist, scope, duration | Each audit row is checks done out of that area's checklist, confirmed (proven by tools), AI suggestions (unverified, to skim), and unanswered checks. An area with no checklist shows its audit score. The Markdown and HTML report show the same count in the AI audit line and a Checks done column. Scope names the top file kinds, why files went to the model, and active skip rules. Per-pass timings stay in the report. |
| **Two-Lane** headline | Markdown (after metadata) + CLI summary | `**Two-Lane:** Fast Brain: 286 file(s) in 2.1s · Slow Brain: bypassed (triage clean) · …` |

---

## 4) After a report

Copy **Fingerprint** from the gate report (Occurrence also works) — [which UUID?](./faq.md#fingerprint-vs-occurrence--which-uuid-for-explain).

| Command | Expect | Example |
|---------|--------|---------|
| `repolens explain <fingerprint\|occurrence>` | Progress + heartbeats; actionable explain MD (outline for mega-files) | `repolens explain a08697ac-a881-53ca-a8a0-92d86ca3da5b --path "$TARGET" --out "$TARGET/reports" -v` |
| `repolens verify <fingerprint>` | Re-check one confirmed Fast Brain finding on that file. No model and no scanner. This is not `--verify-findings`. A review note, a `(runtime)` URL, a scanner finding, and a multi-file heuristic exit 2. | `repolens verify <fingerprint> --path "$TARGET" --out "$TARGET/reports"` |
| `review … --explain …` | Review then deep-dive those UUIDs | `repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only --explain a08697ac-a881-53ca-a8a0-92d86ca3da5b` |
| `repolens pr-summary` | Critical/High suggested-fix Markdown | `repolens pr-summary "$TARGET/reports/gate_review_report_review_2026-08-06_1928.json"` |
| `… --github-summary` | Appends to `$GITHUB_STEP_SUMMARY` | `repolens pr-summary --github-summary` |
| `… --annotate` | `::error` / `::warning` for Actions | `repolens pr-summary --annotate` |
| `repolens score-report …` | Actionability metrics table | `repolens score-report "$TARGET/reports/gate_review_report_review_2026-08-06_1928.json"` |
| `… --json` | Same metrics as JSON | `repolens score-report "$TARGET/reports/….json" --json` |
| `repolens export …` | `--pdf` / `--evidence-pack` / `--due-diligence` / `--executive-summary` / `--report-html`. `--due-diligence` adds secret, CVE, IaC, and cycle lists and is not a rename of `--evidence-pack` | `repolens export "$TARGET/reports/gate_….md" --due-diligence --out "$TARGET/reports"` |
| `repolens export … --report-html` | One self-contained HTML file for the full P1–P3 gate report. Stands alone. `--explain` puts the current code beside the recommended change and does not call the model. | `repolens export "$TARGET/reports/gate_review_report_review_YYYY-MM-DD_HHMM.md" --report-html "$TARGET/reports/gate.html"` |
| `repolens diff-audit A B` | Table, `--json`, or `--format md\|html` client one-pager | `repolens diff-audit a.json b.json --format md --out diff.md` |
| `repolens fix FP` | `--patch` prints a unified diff and does not write the file. A `# Before` / `# After` example is used when present. A Fast Brain `http://`, weak TLS, or missing gitignore name is patched without that example. `--interactive` can apply the one file | `repolens fix <fingerprint> --patch` |
| `repolens blast-radius SEED` | Transitive consumers + % graph + boundaries | `repolens blast-radius pkg/core.py --json` |
| `repolens breaks` | Callers, missing companions, and tests for the git change-set. No scanners and no model | `repolens breaks --path . --format json` |
| `repolens view [JSON]` | Local HTML viewer (`--serve`, `--no-open`) | `repolens view reports/gate_….json --no-open` |
| `repolens portfolio` | Multi-repo scanners batch + `index.md` | `repolens portfolio --paths-file repos.txt --out portfolio-reports/` |
| `repolens feedback down <fingerprint>` | Appends `.repolens-ignore` (local) | `repolens feedback down a08697ac-a881-53ca-a8a0-92d86ca3da5b --reason false_positive --path "$TARGET"` |
| `repolens feedback list` | Lists active ignore entries | `repolens feedback list --path "$TARGET"` |

---

## 5) Project state & packs

| Command | Expect | Example |
|---------|--------|---------|
| `repolens adaptive status` | Fingerprint cache + recommended timeout | `repolens adaptive status --path "$TARGET"` |
| `repolens learn status` | Consent / index status (opt-in) | `repolens learn status --path "$TARGET"` |
| `repolens learn build` | Builds local index under `.repolens/` | `repolens learn build --path "$TARGET" --accept-local-learning` |
| `repolens learn clear` | Deletes index DB (consent kept) | `repolens learn clear --path "$TARGET"` |
| `repolens packs list` | Domain pack table (`azure-sentinel` today) | `repolens packs list` |

Packs are **off by default**. Enable with `--pack <id>` or `[packs] enabled = […]`.  
Pack-only smoke + if/then: [packs-quickcheck.md](./packs-quickcheck.md).

---

## 6) If you see this → it means

| Observation | Meaning | Next step / example |
|-------------|---------|---------------------|
| Summary all zeros after `--scanners-only` | Clean scanners (and packs if any) | Normal — e.g. `repolens review --path "$TARGET" --scanners-only` |
| `LLM bypassed (scanners clean…)` | Triage/`--ci` skipped the model on purpose | Expected; for narrative drop `--ci` or force pack: `repolens review --path "$TARGET" --full --deep --timeout 3600` |
| Many **Medium** findings but Slow Brain bypassed | Floor is **HIGH** — Medium heuristics do not wake LLM | Expected under `--ci`; see [Fast Brain vs Slow Brain](#fast-brain-vs-slow-brain-commands--examples) |
| Report under wrong repo’s `reports/` | Relative `--out reports` follows **shell cwd**, not `--path` | Always use `"$TARGET/reports"` (absolute) |
| `LLM pack: N/200` then bypass | Pack planned, then triage short-circuited | Cosmetic order; still correct |
| Gate confidence 75% / scanners-only | Heuristic confidence without LLM | Normal for `--scanners-only` |
| Exit code **1** with `--fail-on HIGH` | Finding at/above threshold (CI: **scanner** + **`source=graph`** import-cycle rows) | Open report **Import graph** section; or `repolens feedback down <fingerprint> --reason false_positive --path "$TARGET"` |
| `Ratchet breach: runtime cyclicity increased…` | **Rule 1** — cyclicity rose vs baseline | Remove/refactor the new import; or lower debt then `repolens baseline set`; see `path:line` on PR diffs when anchored |
| `Ratchet breach: complexityHotspots increased…` (or `boundaryViolations` / `nearClonePairs`) | Optional baseline `metrics` rose | Fix the extra debt or re-run `baseline set` after an intentional increase; old baselines without `metrics` skip this |
| `ratchet.config_mismatch` note | `[graph]` settings differ from baseline snapshot | After intentional config change: `repolens baseline set --path "$TARGET"` |
| `check --diff` exit **2** (no baseline) | `--require-baseline` or `[graph] require_baseline` | `repolens baseline set --path "$TARGET"` and commit `.repolens/baseline.json` |
| Exit code **2** / `ScannerRequirementError` | `--require-scanners` and a tool missing | `repolens plugins install all --yes` |
| `command not found: repolens` | Venv not activated / not installed | `source .venv/bin/activate` then `repolens version` |
| Unknown command (`packs`, `pr-summary`, …) | Old install | `pip install -e ".[dev]"` from latest clone |
| `Source error` / exit **3** | Clone or remote auth failed | Prefer local `--path`; else [remote-sources.md](./remote-sources.md) |
| Empty `--path` weirdness | Shell `TARGET = …` with spaces | `TARGET=/Users/you/proj` (no spaces around `=`) |
| No `Domain packs:` with `--pack` | Detail is verbose-only | Add `-v`: `… --pack azure-sentinel -v` |
| Ollama timeout / hung LLM | Model slow or not running | `ollama list`; `repolens review … --timeout 1800 -v` |
| `explain` cannot find UUID | Wrong report dir or stale Occurrence | Prefer **Fingerprint**; `repolens explain <fingerprint> --path "$TARGET" --out "$TARGET/reports"` after a JSON report exists |
| `No gate review JSON found` | `--path` / `--out` point at a different cwd/repo | `cd` to the reviewed repo, or pass absolute `--path` / `--out` (error lists dirs searched) |
| Suppressed findings still in Markdown | Listed under Suppressed; excluded from fail-on/SARIF | Intended — `repolens feedback list --path "$TARGET"` |

---

## Fast Brain vs Slow Brain (commands & examples)

RepoLens is a **Two-Lane** product. The CLI summary and Markdown report open with a **`Two-Lane:`** headline so you can see which lane ran.

| Lane | What it is | Default scope | Typical time |
|------|------------|---------------|--------------|
| **Fast Brain** | Deterministic heuristics (+ domain packs) | Matched tree up to **10k** files | **Seconds** |
| **Scanners** | gitleaks / Semgrep / OSV / … | **Full** tree | Seconds–minutes (warm) |
| **Slow Brain** | LLM narrative (`--deep` multi-pass by default) | Triage hits, adaptive pack, or forced full (≤ **200** by default) | **Minutes–hours** (local 32B) |

**Rule of thumb:** Fast Brain + scanners answer “what lights up quickly?” Slow Brain answers “explain and plan fixes on a prioritised slice.” They are not the same cost.

### What each lane can do

| Lane | It can | It leaves to someone else |
|---|---|---|
| **Fast Brain** | Record findings from fixed checks, and a quality scorecard. On the matched files: mega-files, large functions, deep nesting, near-clones, long parameter lists, boolean flags, repeated numbers, logging mistakes, plain HTTP, `.gitignore` secret gaps, CI gaps, standards gaps, agent-context hygiene, and script hygiene. Agent-context hygiene flags hidden Unicode, a download piped into a shell, and an instruction that sends `~/.ssh` or `~/.env`. In `.mcp.json` and `mcp.json` it flags a hardcoded token and an `http://` server that is not loopback. On Python: cyclomatic and cognitive complexity, plus a test-file and test-case count. | Parsing a full language tree (that is Semgrep, or the Python complexity and test counts above), and writing the P1–P3 narrative. |
| **Import graph** | One finding per Python import cycle. It runs beside Fast Brain when the tree has Python. | Other languages. |
| **Scanners** | Secrets, SAST patterns, known vulnerabilities, container and license issues, and infrastructure files. The tree, except skip paths. | A written fix plan. |
| **Slow Brain** | A model answer for Security, then Reliability, then Architecture, plus a Review questions pass when a coverage id is still open. Concrete file and line notes. On a full audit, the architecture themes include DRY, KISS, and SOLID where the code supports them. | The files outside its pack. The report states that count. A pass whose saved files still match is kept. |

Keeping the model in memory skips the load. Each Slow Brain pass is a new prompt, so the time is the read of that prompt and then the writing of the answer. The report splits those two on their own rows.

### Which command runs which lane?

Set once: `TARGET=/Users/[username]/Development/[your-project]`  
Always prefer **absolute** `--out "$TARGET/reports"` (relative `reports` follows the shell cwd, not `--path`).

| Goal | Flags | Fast Brain | Slow Brain | Expect |
|------|-------|------------|------------|--------|
| Inventory only | `--dry-run` | no | no | Tree/stats only |
| Fast lane only (no LLM) | `--scanners-only` | yes | no | Heuristics + scanners in seconds |
| **Fair PR / CI Two-Lane** | `--ci --deep --fail-on HIGH` | yes | only if hits ≥ floor | Often **`Slow Brain: bypassed (triage clean)`** in ~1s when scanners (and heuristic hits at floor) are clean |
| Adaptive deep (no force) | `--deep` (omit `--full`) | yes | adaptive pack | Warm runs may still take a full pack — check headline |
| Force full Slow Brain | `--full --deep` | yes | full LLM pack (≤200) | Often **≥1 h** on local 32B — audit, not a speed demo |
| Changed files only | `--changed` (+ optional `--deep`) | yes | added/changed only | Empty pack if nothing changed |
| Thin LLM | `--no-deep` | yes | single-shot sample | Faster, thinner coverage |

### Copy-paste recipes

```bash
TARGET=/Users/[username]/Development/[your-project]

# 1) Fast Brain + scanners only (seconds) — CQ / hygiene signal without LLM
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only -v

# 2) Fair Two-Lane / PR-style CI (preferred dogfood for *speed*)
repolens review --path "$TARGET" --out "$TARGET/reports" \
  --ci --deep --fail-on HIGH --verbose --timeout 3600

# 3) Adaptive deep without forcing full pack (LLM may still run a large pack)
repolens review --path "$TARGET" --out "$TARGET/reports" \
  --deep --verbose --timeout 3600

# 4) Forced full Slow Brain (release / quality audit — budget an hour+ on local 32B)
repolens review --path "$TARGET" --out "$TARGET/reports" \
  --full --deep --verbose --timeout 3600 --model qwen2.5-coder:32b
```

### Reading the headline (real-shaped examples)

| You ran | Typical `Two-Lane:` / progress | Meaning |
|---------|--------------------------------|---------|
| `--ci --deep` on a clean tree | `Fast Brain: 184 file(s) in 0.1s · Slow Brain: bypassed (triage clean)` · `LLM pack: 0/…` | Correct CI behaviour — **not** a bug |
| `--ci` with only **Medium** heuristics | Same bypass; report still lists Medium/Low Fast Brain rows | Default severity floor is **HIGH** — Medium does **not** wake Slow Brain |
| `--ci` with High/Critical scanner (or floor) hits | `Slow Brain: N file(s)…` · LLM pack = hit files | Expensive lane only where triage pointed |
| `--full --deep` | `LLM pack: 184/184` (or up to max_files) · long wait | You asked for the full Slow Brain sample |

**“Triage clean”** means *clean at the severity floor* (default **HIGH**), not *zero findings*. Fast Brain can still report dozens of Medium nesting / mega-file / hygiene issues while Slow Brain stays off.

When Fast Brain runs, Markdown and JSON reports include a **Quality scorecard (Fast Brain)** section (mega-files, nesting, near-clone clusters, files scanned). Near-clone **findings** are capped separately from the scorecard tally — see [faq.md — near-clones & scorecard](./faq.md#what-are-near-clones-and-the-quality-scorecard-fast-brain).

### Fair dogfood (PatternSorcerer-class)

Use **recipe 2** (`--ci --deep`) when comparing speed or PR cost to other tools. Use **recipe 4** (`--full --deep`) only when you intentionally want a forced Slow Brain pack for quality. Do **not** use `--full` to “show off” Two-Lane speed.

More context: [faq.md — fair dogfood](./faq.md#what-is-a-fair-dogfood-recipe-for-two-lane-speed) · [Two-Lane inventory](./faq.md#how-does-the-200-file-inventory-cap-work-are-the-other-files-at-risk) · [gitignore vs scanners](./faq.md#do-scanners-catch-missing-gitignore-rules) · [ci.md](./ci.md).

---

## Import graph (Python, G1)

Deterministic **Python import-cycle** detection runs automatically when the matched inventory includes `.py` files. It uses **grimp** (core dep) plus AST line-range tagging for function-local imports; results appear as **`source=graph`** findings and an **Import graph** block in Markdown/JSON.

| Topic | Expect |
|-------|--------|
| Scope | Sibling lane to Fast Brain — **not** inside regex-only heuristics; **idle** when zero `.py` in inventory |
| Findings | One **High** (or **Critical** for large SCCs) finding **per cycle group** — category `arch.import_cycle` |
| Census | A module nothing else imports, and a module still imported after a removed import, are lines under Module dependencies. They are not findings and they do not change exit code 1 |
| Function butterfly | A confirmed P1 or P2 issue lists up to four callers and four callees. A note, a P3 issue, and an unresolved line omit it. It does not change exit code 1 |
| `--scanners-only` | Graph lane still runs when `.py` is present; no LLM required |
| `--ci --fail-on HIGH` | **Graph** counts like **scanner** under triage (`scanner_only`); heuristic/LLM rows do not fail the gate |
| Config | `[graph]` in `.repolens.toml` — `packages`, `type_only`, `local_imports`, `critical_scc_size` (see `.repolens.example.toml`) |
| MCP / IDE graph | Optional **G3** — [mcp.md](./mcp.md); CLI remains the primary gate |
| Precomputed edges | `repolens.graph.adapters.load_precomputed_edges(path)` ingests a JSON edge list (stub for future Sonargraph/SCIP); production reviews use grimp |

Example CI recipe (graph failures fail like scanner High):

```bash
TARGET=/Users/[username]/Development/[your-project]
repolens review --path "$TARGET" --out "$TARGET/reports" \
  --ci --scanners-only --fail-on HIGH -q
```

FAQ: [Python import cycles](./faq.md#python-import-cycles-import-graph-g1).

---

## Import graph ratchet (Python, G2)

Graph-only **Rule 1** gate: runtime cyclicity must not **increase** vs `.repolens/baseline.json`. Optional `metrics` (boundaries, complexity issues, near-clone clusters) fail the same command independently when present. Primary CI path — no LLM, no scanners required.

| Command | Expect | Exit |
|---------|--------|------|
| `repolens baseline set --path "$TARGET"` | Writes baseline JSON; prints cyclicity, fingerprints, optional metrics | **0** ok · **3** graph failed/skipped |
| `repolens baseline show --path "$TARGET"` | Prints path, cyclicity, fingerprint count | **0** · **2** missing baseline |
| `repolens check --diff --require-baseline --path "$TARGET"` | Compares current graph to baseline; `+`/`-` fingerprint delta on stdout | **0** pass · **1** breach · **2** missing baseline or forgot `--diff` · **3** graph failed/skipped |
| `repolens review … --ratchet` | Same ratchet after report (with or without `--fail-on`) | **1** if either ratchet or `--fail-on` trips |

CI recipes: [ci.md — cyclicity ratchet](./ci.md#python-cyclicity-ratchet-fast-gate-g2). FAQ: [ratchet ladder](./faq.md#cyclicity-ratchet-baseline-g2).

### Fast diagnostics and graph queries (editor / CI)

No LLM. `--dry-run` stays inventory-only.

| Command | Expect | Exit |
|---------|--------|------|
| `repolens check --path . --format sarif` | Fast Brain + cycles + architecture → SARIF on stdout | **0** clean · **1** findings · **2** usage · **3** graph failed when graph is required |
| `repolens check --path . --format jsonl` | Same rows as JSON lines (`path`, `line`, `ruleId`, `severity`, `message`) | same |
| `repolens graph deps MODULE --path .` | Direct imports | **0** · **3** graph not OK |
| `repolens graph dependents MODULE --path .` | Importers | **0** · **3** |
| `repolens graph cycles --path . --format json` | Cycle groups + cyclicity | **0** · **3** |
| `repolens graph edges --path . --format json` | Gated edges | **0** · **3** |
| `repolens graph would-cycle --from A --to B --path .` | Pre-flight cycle check | **0** no enlarge · **1** would cycle · **3** |
| `repolens graph breakup --path . --format json` | Candidate cuts (weight + edges) | **0** · **3** |
| `repolens graph breakup --omit-edge A:B` | Cyclicity if that import were gone (preview only) | **0** · **2** bad token · **3** |
| `repolens graph map --path .` | Dependency outline, package rollup, and communities. A review does not write that map | **0** · **3** graph not OK |
| `repolens badge --out repolens-badge.svg` | Writes the packaged 130×20 pill. No network | **0** · **2** if the packaged SVG is unsafe |
| `repolens tui REPORT.json` | Lists P1, P2, and P3. `o` opens the line. `s` appends `.repolens-ignore`. Does not change exit code 1 | **0** · **2** on Windows or a non-JSON report |
| `repolens duplicates --path . --format json` | Near-clone spans | **0** |
| `repolens ignore add --path . --id ID` | Append `.repolens-ignore` | **0** · **2** usage |
| `repolens hotspots --path . --since 6.months` | Git churn table (path, commits, added, deleted) | **0** · **2** bad `--since` · **3** not git |
| `repolens breaks --path .` | Callers, missing companions, and importing tests for the change-set | **0** · **2** bad `--since` or `--format` · **3** not git |
| `repolens journal --path .` | Post-mortem (pass/queue times, verify, resume hint) + `chars_in`/`chars_out` (not a Metis %) | **0** |

`repolens check --diff` without `--format` is unchanged for existing CI scripts.

---

## Architecture DSL (G4)

Strict **`repolens.yaml`** (or `.repolens/architecture.yaml` / `architecture.json`) boundaries verified by the G1 graph. Schema: packaged `architecture/schemas/architecture.schema.json`.

```yaml
schemaVersion: 1
boundaries:
  - name: domain
    path: src/domain/**
    allowed_imports: []
  - name: api
    path: src/api/**
    allowed_imports: [domain]
```

| Command | Role | Exit |
|---------|------|------|
| `repolens check architecture --path "$TARGET"` | Deterministic boundary verify + print weighted FAS **candidates** | **0** ok · **1** violations · **2** missing/invalid DSL · **3** graph failed |
| `repolens check architecture --json` | Emit remediation context (subgraph + FAS candidates) for LLM / agents | same |

**FAS = candidate:** lightest feedback-arc-set cuts are suggestions only — choose the cut that respects layer direction. See zugel-comparison-and-roadmap.md.

---

## MCP graph tools (G3)

Optional secondary query surface for agents. **Primary gate remains CLI/CI.**

```bash
pip install 'repolens-audit[mcp]'
repolens-mcp --path /absolute/path/to/repo
uvx --from 'repolens-audit[mcp]==1.3.1' repolens-mcp
```

`server.json` records that server for the MCP registry. This checkout does not publish the registry entry.

Docs: [mcp.md](./mcp.md). `repolens mcp config` prints the server entry and writes an editor file only with `--write cursor`, `--write claude`, or `--write both`. Tools: `repolens_check_dependency`, `repolens_would_create_cycle`, `repolens_query_dependencies` / `_dependents`, `repolens_get_legal_imports` (with a G4 DSL), and `repolens_what_breaks`.

---

## 7) Approximate duration

**Split the clock:** inventory + scanners are usually **seconds**; a full local **deep LLM** review is often **hours**, even on a high-end Mac. RAM/CPU headroom helps, but Ollama prompt eval + multi-pass generation dominate.

### Dogfood anchors (local Ollama, deep on by default)

Measured on an **Apple M4 Pro / 128 GB** class machine (not a guarantee for your model/repo):

| Inventory size | Full `review` / `sentinel` (deep, local model) | Notes |
|----------------|------------------------------------------------|--------|
| ~200+ reviewable files | often **~1 hour or more** | Multi-pass deep; long “waiting for first token” is normal |
| ~800+ reviewable files | often **~2–3+ hours** | Worse with larger models / fuller packs |
| Same trees, `--scanners-only` | typically **~1–15 s** warm | Pack heuristics add negligible time |

Smaller packs (`--ci` bypass, `--changed`, `--no-deep`) cut LLM time a lot; they do **not** make a full-repo deep pass “a few minutes.”

### By workload (order-of-magnitude)

| Workload | High-end Apple Silicon (e.g. M4 Pro) | Mid Win/Linux laptop | Small CI (2 vCPU) |
|----------|--------------------------------------|----------------------|-------------------|
| `version` / `packs list` / `feedback list` | &lt;1 s | &lt;1 s | &lt;1 s |
| `plugins install all` (first time) | ~1–5 min | ~2–10 min | ~2–10 min |
| `--dry-run` | ~1–5 s | ~1–10 s | ~2–15 s |
| `--scanners-only` (± `--pack`) | ~1–15 s (warm) | ~5–60 s | ~15 s–few min |
| `--ci` **clean** → LLM bypass | ≈ scanners-only | ≈ scanners-only | ≈ scanners-only |
| `--ci` **with scanner hits** (small LLM pack) | often **tens of minutes** | often **tens of minutes–1+ h** | prefer scanners-only / cloud |
| Full deep + **Ollama** (~200 files) | often **≥1 h** | often **1–3+ h** | not for every PR |
| Full deep + **Ollama** (~800 files) | often **~2–3+ h** | often **several hours** | use scheduled audit only |
| Full deep + **cloud** API | still **many minutes–1+ h** (tokens/passes) | similar | cost/latency — prefer `--ci` |
| `explain` one UUID | often **minutes** (model-bound) | similar | similar |
| `pr-summary` / `score-report` / `export` | &lt;2 s | &lt;2 s | &lt;5 s |

**Why LLM feels “stuck”:** local models spend a long time on **prompt evaluation** before the first token; deep mode runs **several** large passes. Heartbeats (`-v`, default `--heartbeat 15`) show progress — see [faq.md](./faq.md).

**For PR CI:** use `--ci` / scanners-only so clean diffs finish in seconds–minutes. Reserve full deep for overnight or release audits.

---

## 8) Troubleshooting

Work top-down. Most “broken” first runs are install, PATH, or provider setup.

### A. CLI not found or wrong version

1. `which repolens` / `Get-Command repolens` — is it your `.venv`?
2. `repolens version` — matches the clone you expect?
3. From clone: `source .venv/bin/activate` then `pip install -e ".[dev]"`.
4. Still wrong? `hash -r` (bash) or open a new shell.

### B. Init / model / “nothing happens” on full review

1. Confirm you need LLM: for gates only, use `--scanners-only` or `--ci`.
2. `repolens init --provider ollama` (or cloud) — config must exist.
3. Ollama: `ollama list` and `curl -s localhost:11434/api/tags` — daemon up?
4. Cloud: env var set in **this** shell (`echo $OPENAI_API_KEY` non-empty)?
5. Raise wait: `--timeout 1800` or `REPOLENS_TIMEOUT=1800`.
6. See heartbeats: drop `-q`; use `-v`; `--heartbeat 15` (default).

### C. Scanners missing or always skipped

1. `repolens plugins status` — which tools are missing?
2. `repolens plugins install all --yes` then re-check status.
3. `--scanners off` explicitly disables — omit it for `auto`.
4. `--require-scanners` turns soft-skip into exit **2** — install or drop the flag.
5. SBOM/licenses need **Trivy** installed and enabled — [scanners.md](./scanners.md).

### D. CI / `--fail-on` surprises

1. Read the Markdown **and** JSON under `reports/` (or Action artifact).
2. With `--ci`, fail-on prefers **scanner** findings — LLM-only rows usually do not sole-fail.
3. **`--fail-on`** = build gate (exit code). **`--format md` / PDF / `--sarif`** = artifacts for humans or ASPM — do not conflate; you can gate with `--fail-on HIGH` and skip Markdown (`--format json` only) or add `--format both` for an executive pack.
4. External tool SARIF: `--import-sarif` (repeatable) — [scanners.md](./scanners.md#import-third-party-sarif-codeql-sonar-eslint-).
5. Suppress noise with `.repolens-ignore` / `repolens feedback down` — [rules.md](./rules.md).
6. Action recipe: [ci.md](./ci.md).

### E. Remotes / clone failures

1. Exit **3** → auth or network on clone.
2. GitHub: `GITHUB_TOKEN` / `GH_TOKEN` or `gh auth token`.
3. Bitbucket / HF: see [remote-sources.md](./remote-sources.md).
4. Prefer local `--path` when the repo is already on disk.

### F. Packs / explain / feedback

1. Packs: `repolens packs list` → `--pack azure-sentinel -v` — [packs-quickcheck.md](./packs-quickcheck.md).
2. Explain: copy **Fingerprint** (`stableId` in JSON); **Occurrence** (`runId`) also works. Pass `--path` / `--out` if needed.
3. Feedback: `feedback down <fingerprint>` only writes local ignore — nothing uploads.

### G. Still stuck

1. Re-run with `-v` and note the last `→` phase line.
2. Check [faq.md](./faq.md) and [SUPPORT.md](./SUPPORT.md).
3. Open a bug with: OS, `repolens version`, exact command, last phase lines (redact secrets).
