# FAQ

## Decisions in plain English (start here)

If you will read the report and not run the tool, start with [for-everyone.md](./for-everyone.md). This table is for the person setting RepoLens up.

| Question | Plain answer |
|----------|--------------|
| **What does the score mean?** | How complete this review was. A high score means the checklist was answered. It does not mean the project is safe. See [for-everyone.md](./for-everyone.md). |
| **What if one change affects other files?** | The report records it. A review of what changed says how many files were included. A review of the whole project says there was no limited change-set. |
| **Are the extra checkers a known version?** | Yes, when installed with `repolens plugins install` or the container: Semgrep 1.181.0 and Checkov 3.3.9, including the pieces they need. That install expects Python 3.12. |
| **How do I install?** | `pip install "repolens-audit[scanners]==1.3.1"` then `repolens init --provider ollama`, `repolens setup --path .`, and `repolens review --path .`. Dist name on PyPI is **`repolens-audit`**; CLI stays `repolens`. See [install-extras.md](./install-extras.md). |
| **Which command do I run?** | First review: `repolens init`, then `repolens setup --path .`, then `repolens review --path .`. Fast gate: `repolens which pr`. Full due diligence: `repolens which audit`. `--explain` says why. Unknown names exit 2. See [which-command.md](./which-command.md). |
| **Do I need an AI key?** | For cloud AI (ChatGPT-style providers), **yes—you use your own key**. You can also run AI **on your own computer** (no cloud key). Scanners-only (`--scanners-only`) needs no AI key. |
| **Is it self-sufficient?** | The download is the **review process and templates**, not a free built-in AI brain. For a full written review you add **your cloud key** or a **local AI**. For maximum privacy, use local AI. |
| **Extra security software?** | Kept **optional** so the default install stays small. Use tools on your `PATH`, or `repolens plugins install` / `repolens-audit[scanners]`—no forced huge downloads. |
| **OWASP / CVE?** | **AI** explains security themes (OWASP-style) in *your* code with fix suggestions. **OSV / Semgrep / gitleaks** list deterministic evidence (**CVE** IDs, secrets, SAST). AI alone is not a complete CVE list. |
| **Does it learn from my repo?** | **Yes (opt-in):** on your machine only, off by default, and we tell you before it starts (`repolens learn`). We don’t upload your project to train a central RepoLens model. If you use cloud AI, that provider may still see code excerpts you send for the review. |
| **What is `.[dev]` / `.[scanners]`?** | Optional **pip extras when installing RepoLens** (listed in RepoLens’s `pyproject.toml`). They are **not** part of the project you review. See [install-extras.md](./install-extras.md). |
| **I have Ollama — why does review fail?** | RepoLens needs a one-time `repolens init --provider ollama` (writes `~/.config/repolens/config.toml`). `init` uses a model from `ollama list` when `--model` is omitted. See [setup-ai-and-scanners.md](./setup-ai-and-scanners.md#option-b--local-ai-on-your-computer-eg-ollama). |
| **Does AI review every file?** | **No (Slow Brain).** LLM sample defaults to top **200** files. **Fast Brain** heuristics run on a much larger matched set (default 10k). Scanners walk the tree, except skip paths. See [Two-Lane / inventory](#how-does-the-200-file-inventory-cap-work-are-the-other-files-at-risk). |
| **Which UUID for `explain`?** | Copy the **Fingerprint** (preferred). **Occurrence** also works. See [finding fields](#what-do-finding-fields-mean). |
| **Python import cycles?** | **Always on** when the matched inventory includes `.py` files: deterministic **grimp** graph + Tarjan SCCs (`source=graph`). Non-Python repos skip the lane silently. See [import graph FAQ](#python-import-cycles-import-graph-g1). |
| **Cyclicity ratchet?** | Optional **Rule 1** gate: fail only when **runtime cyclicity** rises vs a stored baseline (`repolens baseline set` → `repolens check --diff`). Same section — [ratchet ladder](#cyclicity-ratchet-baseline-g2). |

The plain-language summary is in the decisions section above.  

**Setup steps for all three options:** [setup-ai-and-scanners.md](./setup-ai-and-scanners.md) (cloud key · local Ollama · scanners only).

---

## How does the 200-file inventory cap work? Are the other files “at risk”?

**Two-Lane product (Phase 6.11):**

| Lane | Default scope | Role |
|------|---------------|------|
| **Fast Brain** | Up to **10 000** matched files (`[fast_brain].max_files`; `0` = uncapped) | Parallel regex/line/stat heuristics + domain packs; fingerprints |
| **Slow Brain** | Top **200** (`[general].max_files`) | LLM deep / single-shot sample; `--ci` triage often fewer (hit files only) |
| **Scanners** | **Full tree** | gitleaks / Semgrep / OSV / Trivy / Checkov |

What each lane checks, and what it leaves alone, is in [command-atlas.md — what each lane can do](./command-atlas.md#what-each-lane-can-do). The [PyPI page](../README.md#fast-brain-and-slow-brain) and [plain-language guide](./for-everyone.md) name the same three lanes.

**Yes — for the LLM narrative** the rest of the tree is unreviewed by the model. **No — for Fast Brain + scanners** on typical repos under the Fast Brain cap.

**How priority order is chosen** (both lanes share the same sort, then different caps):

1. Walk the tree (skip `.git`, `node_modules`, `reports`, binaries, etc.).
2. Drop files over ~200 KB.
3. Assign a **priority band** from path/name hints (`security`, `auth`, `jwt`, `secret`, … → band 1; controllers/services → band 2; else band 3).
4. Sort by `(priority_band, path)`; Fast Brain keeps up to its cap; LLM pool is the first `general.max_files`.

Fast Brain heuristics are **not** AST parsers (that stays Slow Brain or Semgrep). Progress shows Fast vs Slow counts; provenance has `fastBrainFiles` / `llmPackFiles`.

### Org / multi-project reality

| Concern | Honest answer |
|---------|----------------|
| 5k–50k file monorepo | LLM pack is a **sample** (often &lt;1%), not enterprise “we reviewed everything” |
| Remaining files “at risk”? | **For AI narrative — yes, unreviewed.** For secrets/CVE/SAST — scanners still cover the tree when enabled, except skip paths |
| Many repos to check | Deep local LLM is often **≥1 h per ~200-file pack** (hours on larger packs). That does not scale as “run full deep on every project tonight” |
| What to run day-to-day | `--scanners-only` or `--ci --fail-on HIGH` (LLM bypass when scanners clean) |
| When to run deep LLM | Scheduled / release audits, or hot-path packs (`--changed`, triage hits) — not every PR |
| Raise `max_files` alone? | Makes deep runs **longer**; does not by itself create safe full-repo AI coverage |

Do **not** position RepoLens as replacing CodeQL/Semgrep/Dependabot fleet coverage. It adds a structured dual-review layer on a **prioritised slice**, plus optional full-tree scanners.

Reports and the CLI summary now open with a **Two-Lane** headline (Fast Brain file count ± lane seconds · Slow Brain pack or “bypassed” · duration · severity counts). Use it to sanity-check that lane scopes match what you intended.

Related: [command-atlas.md](./command-atlas.md) · [command atlas durations](./command-atlas.md#7-approximate-duration) · [Fast Brain vs Slow Brain commands](./command-atlas.md#fast-brain-vs-slow-brain-commands--examples).

---

## What is a fair dogfood recipe for Two-Lane speed?

When demoing or comparing RepoLens to other tools on a PatternSorcerer-class repo (~200–800 reviewable files), **do not lead with `--full`**. That forces a full Slow Brain pack even when adaptive mode would shrink it — a warm run on local **32B** can still sit around **~1 hour**, which is an unfair “speed” story.

| Goal | Prefer | Expect |
|------|--------|--------|
| Show Two-Lane scope honestly | `--ci` triage **or** default adaptive (no `--full`) | **Fast Brain** ≈ whole matched tree (up to cap); **Slow Brain** ≈ triage hit files or pack cap — check the **Two-Lane** headline |
| PR-style gate | `repolens review --ci --fail-on HIGH …` | Often **Slow Brain bypassed** when scanners are clean at the floor |
| One-flag presets | `--preset pr` (scanners-only, **zero LLM/Ollama**) · `--preset changed` (`--git-diff auto --deep`, 900 s) · `--preset release` (`--full --full-audit --deep`, 3600 s) | Explicit flags override. **`pr` does not imply `--fail-on HIGH` or `--ci`** — add those yourself. **PR fail gate:** `--ci --fail-on HIGH` (see row above). **One-command kit:** `repolens audit` (= release + ratchet + verify) |
| Release / forced full LLM sample | `--full --deep --timeout 3600` | Slow Brain ≈ `general.max_files`; budget time |

**Latency honesty:** Fast Brain heuristics finish in **seconds** on typical trees. A local **qwen2.5-coder:32b** Slow Brain pass is still usually **much slower** than a cloud **Claude Haiku**-class API on the same pack — model size and prompt eval dominate, not “RepoLens overhead”. For apples-to-apples **quality** demos, compare cloud-to-cloud or local-to-local; for **CI speed**, use `--ci` or `--scanners-only`.

Copy-paste recipes: [command-atlas.md — Fast Brain vs Slow Brain](./command-atlas.md#fast-brain-vs-slow-brain-commands--examples).

---

## Python import cycles (import graph, G1)

When a review’s matched inventory includes **Python** files, RepoLens runs a **sibling deterministic lane** (beside Fast Brain heuristics) that builds an internal import graph with **[grimp](https://github.com/seddonym/grimp)** (core dependency — no optional extra). It reports **runtime strongly connected components** as **`source=graph`** findings (`arch.import_cycle`, priority P3): **exactly one finding per cycle group**, not one per module.

| Topic | Plain answer |
|-------|--------------|
| **Always on?** | Yes for Python in the inventory. Pure JS/Go/etc. trees with **no** matched `.py` → lane idle (no durability gap). |
| **Package names** | Inferred from layout (`src/` children, flat packages, `pyproject.toml` hints) unless you override `[graph] packages = […]` in config. Script folders without importable packages may yield an empty graph — expected, not a crash. |
| **CI `--fail-on`** | Under `--ci` / `scanner_only`, **graph** findings count like **scanner** rows (High/Critical can fail the gate). Heuristic and LLM findings stay excluded unless you drop `scanner_only`. |
| **MCP / DSL** | Optional. MCP: [mcp.md](./mcp.md). Architecture DSL: `repolens check architecture` + `repolens.yaml` (G4). CLI/CI remains the primary gate. |
| **Sonargraph / SCIP** | Python stays **grimp**. Custom JSON edge lists exist today. **SCIP JSON ingest** + tree-sitter imports for JS/TS/Go/Rust/C# are specified in graph-languages-scip.md (#95) — not an indexer we run. |

### Cyclicity ratchet (baseline, G2)

Short ladder for CI or pre-commit (seconds, no LLM):

| Step | What to run |
|------|-------------|
| 1 | `repolens baseline set --path .` — writes `.repolens/baseline.json` (cyclicity, cycle fingerprints, optional `metrics`). Commit the file if you want baseline updates reviewed in PRs. |
| 2 | `repolens check --diff --require-baseline --path .` — primary gate on every PR or hook. |
| 3 *(optional)* | `repolens review --ratchet …` or `[graph] ratchet = true` — same Rule 1 after a review (combines with `--fail-on`). |

**Rule 1 (one line):** the gate fails only when **runtime cyclicity** (∑ *n²* over cycle groups) is **strictly greater** than the baseline — not when fingerprints shuffle but the score stays flat or improves.

**After `[graph]` config changes** (e.g. `local_imports`, `type_only`): run **`repolens baseline set`** again once the change is intentional. Until then you may see a `ratchet.config_mismatch` note; Rule 1 still applies.

Analysis failures (SyntaxError, discovery miss) append **`graph.analysis_failed: …`** durability gaps and **do not** abort the review. Commands: [command-atlas — Import graph](./command-atlas.md#import-graph-python-g1) · [ratchet commands](./command-atlas.md#import-graph-ratchet-python-g2).

---

## How is RepoLens different from prompt-paste review tools?

| | RepoLens CLI | Prompt-paste / chat workflows |
|--|--------------|-------------------------------|
| Output | Structured gate reports, SARIF, CI exit codes | Text in a chat thread |
| Remediation | **`repolens explain`** — symbol **moves**, import **diffs**, outline evidence, Mermaid (grounded in the repo) | You copy suggestions by hand |
| Scanners | Optional gitleaks / Semgrep / OSV / Trivy / Checkov on the tree, except skip paths | Usually none unless you paste scanner output yourself |
| Grades | **Gate / band confidence** = review-package adequacy — **not** “% secure” and **not** cross-repo percentile ranks | Some SaaS tools show population percentiles — RepoLens does **not** (privacy-first local CLI; no central corpus) |

Playbooks in chat and RepoLens share review *ideas*; they are not the same product surface. See [using-playbooks.md](./using-playbooks.md).

**Sourcery / CodeRabbit** optimise for PR/IDE velocity (inline comments, summaries, refactor idioms); **RepoLens** is the portable dual-review **gate/audit** (P1→P3 playbooks, scanners, SARIF/SBOM, BYOK/local). Use them together — see repolens-vs-appsec-tools.md — PR/IDE velocity tools.

---

## Do scanners catch missing `.gitignore` rules?

**Usually no — and we do not claim they do.** **gitleaks** finds **secret content** in the working tree and, when the path is a git checkout, in **commit history** (P1 `sec.repo_hygiene_secrets`). **Missing `.env` / credential patterns in `.gitignore`** come from **Fast Brain heuristics** (`heuristic.gitignore_secrets`) — a separate hygiene hint, not a live secret scan. Treat those rows as hygiene hints; confirm with your policy and scanners. Heuristic and LLM twins on the same theme (e.g. gitignore + `sec.repo_hygiene_secrets`) are **clustered** so the report does not list three near-identical `.gitignore` issues.

---

## What are near-clones and the Quality scorecard (Fast Brain)?

**Near-clones** are Fast Brain heuristics (`source=heuristic`, category `quality.near_clone`) that flag similar code blocks across files. Findings use **physical** file:line numbers. Header comments, import-only windows, and common generated paths are suppressed.

| Knob | Default | Role |
|------|---------|------|
| `max_clusters` | **50** | Scorecard tally (clusters counted) |
| `max_findings` | **10** | Max near-clone **Issues** in the findings list |

When more clusters exist than `max_findings`, the scorecard still tallies clusters (up to `max_clusters`) and an omission note appears. Tune or disable via `[fast_brain.near_clones]` in `.repolens.toml` — see [`.repolens.example.toml`](../.repolens.example.toml).

**Quality scorecard (Fast Brain)** is a compact Markdown + JSON block (`report.quality`) with mega-files, deep nesting, near-clone tallies (clusters, occurrences, findings emitted), and files scanned. It is a **DRY/KISS posture signal**, not an architecture certification and **not** a Sonargraph-style clone explorer. The Markdown legend maps Near-clones→DRY, Mega-files→KISS/SRP-proxy, Deep nesting→KISS. **Import-cycle cyclicity is not on this scorecard** — that is the Python import-graph / ratchet path (G1 / G2), framed as a DIP / layering signal.

---

## Do we check SOLID / KISS / DRY?

**Honest answer: posture signals and checklist prompts — not certification.**

| Layer | What you get |
|-------|----------------|
| Fast Brain scorecard | Near-clones (DRY), mega-files / nesting (KISS; mega-files also as a coarse SRP proxy) |
| Import graph | Runtime cycles with Dependency Inversion (DIP) / module-boundary language |
| Slow Brain (full audit) | Extended themes `arch.dry`, `arch.kiss`, `arch.solid_*` — concrete file/line findings only; playbooks forbid textbook lectures |

RepoLens does **not** run a Sonar-style OOP rule engine or claim “SOLID certified.” Prefer named themes when evidence is concrete; otherwise Core themes (`arch.duplication`, `arch.structure_size`, …) remain correct.

---

## Do we measure complexity and test coverage?

**Complexity (Fast Brain, Python MVP):** cyclomatic (McCabe) + cognitive complexity via stdlib `ast` (zero extra deps). Clean functions stay on the scorecard only; Issues start at cyclo ≥ 11 or cognitive ≥ 16. Markdown lists the highest cognitive scores and titles the four `[complexity]` settings on the chart: `hotspot_limit` (default 10), `top_n_ai_explanations` (default 5), `cyclomatic_high` (default 20), and `cognitive_high` (default 25, the chart line). The file cell says `imported by N` when the import graph measured how many other modules import that file. The module census also names a module nothing else imports, and a module a change stopped importing when another module still imports it. Those lines are not findings and they do not change exit code 1. A confirmed P1 or P2 issue lists that function's callers and callees. A review note and a P3 issue omit that list. Slow Brain gets detailed refactor help for at most **`top_n_ai_explanations`** High-band hotspots (cyclomatic above 20 or cognitive above 25; default **5**, max 10). A Medium hotspot stays on the table and is not sent. See complexity-and-cognitive-ai.md. A model note on the same file and line as a confirmed finding is dropped. Two model notes on that line collapse to one when one title is a prefix of the other, and a checklist category (`sec.`, `rel.`, or `arch.`) stays.

**`--changed-only` and the badge:** `--changed-only` with `--fail-on` exits 1 only when the finding's file is in the git change-set. Other findings stay in the report. `repolens badge` writes the packaged 130×20 pill and does not use the network. `repolens fix --patch` also writes a diff for a Fast Brain `http://` URL, a weak TLS token, or a missing gitignore name, and leaves the file unchanged. `repolens export --due-diligence` adds the secret, CVE, IaC, and cycle lists to the evidence-pack members. A missing list is named. `repolens tui` lists P1, P2, and P3 and exits 0. On Windows it exits 2.

**Test inventory (Fast Brain):** counts **test files and test cases** (Python `def test_*` / `unittest.TestCase` methods), not a misleading file-only ratio. Scorecard: `Test files | Test cases | Ratio (tests/production function)`.

**Line/branch coverage %:** import artifacts from **coverage.py**, Istanbul/nyc (LCOV), JaCoCo, etc. (v1 `--import-coverage`) — RepoLens does **not** reimplement tracers. Companion complexity tools (radon, ESLint `complexity`) → SARIF → `--import-sarif` ([ci.md recipes](./ci.md#companion-recipes-sonar--qodana--brakeman--pmd--bearer--nuclei--zap)).

**Scenario adequacy (Slow Brain):** Right-BICEP-style gaps emphasise **B / E / Negative** paths; playbooks forbid speculative **P** (performance) lectures without evidence. **Line coverage ≠ scenario adequacy.**

JS/TS/Java native complexity parsers: optional `pip install "repolens-audit[complexity]"` (v1+).

---

## What is the adaptive cache (Phase 5)?

On each review RepoLens can maintain `.repolens/repolens.sqlite` (local): file fingerprints + run timings + optional FTS content (opt-in). Later runs prefer **changed + P1** files (`adaptive.mode=auto`), and store a **recommended timeout** per project.

| Flag / config | Effect |
|---------------|--------|
| *(default)* `adaptive.mode=auto` | Warm re-review: smaller LLM pack (changed + hot paths) |
| `--changed` | LLM pack = added/changed only; if none, **reuse last successful LLM** snapshot from `.repolens/` (merge fresh scanners) — not newest `reports/*` |
| `--full` | Force full LLM pack (ignore adaptive selection) |
| `--timeout N` / `REPOLENS_TIMEOUT` / `[model].timeout_seconds` | Explicit timeout — **always wins** over the recommendation |
| `repolens adaptive status --path .` | Fingerprints, pending diff, recommended timeout |
| `[adaptive] enabled = false` | Disable fingerprint cache / pack selection |

**Timeout resolution order:** CLI `--timeout` → `REPOLENS_TIMEOUT` → explicit `[model].timeout_seconds` → `meta.recommended_timeout_seconds` (from prior runs) → provider default (Ollama 900s, cloud 120s). `--timeout` is how long to wait for the **first token**. After that, the stream ends only when it goes silent (`[model] silence_timeout_seconds`, default 300). A review that keeps receiving tokens is allowed to finish. Reviews that share one local model take turns one pass at a time. Cloud keys are not queued.

**Important:** with `adaptive.mode=auto`, if fingerprints show **no added/changed files**, RepoLens still takes a **full LLM pack** (avoids under-reviewing). That is why a “warm” PatternSorcerer run can still be ~1h on a local 32B. For a true smoke:

| Goal | Command |
|------|---------|
| Unit only (seconds) | `python -m pytest tests/test_themes.py tests/test_report.py -q` |
| Scanners only (minutes) | `repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only` |
| LLM only if files changed (else reuse last AI findings) | `repolens review --path "$TARGET" --out "$TARGET/reports" --changed --deep --timeout 900` |
| Force full pack (slow) | `repolens review --path "$TARGET" --out "$TARGET/reports" --full --deep --timeout 3600` |
| Full audit + Extended themes | add `--full-audit` (slowest) |

Fingerprints never store file contents. FTS content learning stays opt-in (`repolens learn` + consent). Design: phase-5-adaptive-cache-and-recommendations.md.

---

## What is deep coverage?

**Deep mode** (default **on** for LLM runs) runs heuristics, then chunked P1→P3 passes with a **rules registry** checklist (coverage IDs), and merges/dedupes into one report. Use `--no-deep` for a single-shot LLM call (faster, thinner on large repos).

| Flag / config | Effect |
|---------------|--------|
| *(default)* / `--deep` | Multi-pass deep coverage + heuristics + coverage tally |
| `--no-deep` | Single-shot LLM (legacy thin path) |
| `--full-audit` | Deep **and** full architecture checklist + scores |

## What language do reports use?

Report chrome (Metrics, Coverage, About, Disclaimer) and LLM/heuristic finding prose are written in **British English** (e.g. behaviour, organise, analyse, prioritise). Prompts instruct the model accordingly; code identifiers and paths stay as in the repo.

## How do we harden RepoLens against its own dogfood noise?

Self-review on this repo should not drown in agent scratch (`.superpowers/`), heuristic fixtures, or pedagogical “password” mentions in playbooks.

## What do finding fields mean?

Each issue in the Markdown / JSON report is a structured finding. Plain meanings:

| Field | Means | Typical use |
|-------|--------|-------------|
| **Severity** | How bad if true: `CRITICAL` → `LOW` | `--fail-on`; triage floor |
| **Priority** | Review band: **P1** security · **P2** bugs/reliability · **P3** architecture/quality | Report section; dual-review order |
| **File** / **Line** | Where the tool believes the issue is | Open in editor; SARIF when verified |
| **Category** | Rule / theme id (e.g. `heuristic.mega_file`, `sec.injection`, `gitleaks`) | Grouping; suppressions by `file`+`category` |
| **Fingerprint** | Identity of the *issue* across runs (from category + file + title). JSON field: `stableId`. | **Prefer this** for `repolens explain`, ignore, and `feedback down` |
| **Occurrence** | This *appearance* in tonight’s report only. Changes every run. JSON field: `runId`. | Optional; also accepted by `explain` if you copied that UUID |
| **Source** | Who produced it: `scanner` · `heuristic` (Fast Brain / packs) · `llm` | CI `--fail-on` often prefers scanners; honesty about provenance |
| **Location** | Whether `file`+`line` was verified against disk (`anchorQuote` / scanner evidence) | Unverified → omitted from SARIF (GitHub won’t get a bad line) |
| **Explanation** | Why this matters in *this* codebase | Human review |
| **Impact** | What goes wrong if unfixed (required for Critical/High) | Risk communication |
| **Recommended fix** | What to do | Remediation |
| **Code example** | Concrete fix snippet (required for Critical/High) | Copy/adapt |
| **Fix timing** | `immediately` · `before launch` · `after launch` · `if time permits` | Planning |
| **OWASP** / **CWE** | Optional taxonomy tags when the model/scanner supplies them | Mapping to standards |

### Fingerprint vs Occurrence — which UUID for `explain`?

**Yes — you can use either.** There is no third “explain UUID.”

| You copy… | Works with `explain`? | Prefer when… |
|-----------|----------------------|--------------|
| **Fingerprint** | Yes | Everyday use — same value next week; also for ignore / feedback |
| **Occurrence** | Yes | You only want *this* report’s row (advanced / debugging) |

Default habit: **always copy Fingerprint.**

Lookup order inside RepoLens: match **Occurrence** (`runId`) first if present, else **Fingerprint** (`stableId`).

JSON still uses `stableId` / `runId` for compatibility; Markdown shows the human labels above.

Schema:  · design:.

## How do I deep-dive one finding (Phase 6 explain)?

Copy the finding’s **Fingerprint** (or **Occurrence** — both work). After a review:

```bash
# preferred — Fingerprint from the report
repolens explain a08697ac-a881-53ca-a8a0-92d86ca3da5b --path "$TARGET" --out "$TARGET/reports"

# also fine — Occurrence from the same finding
repolens explain caf11d8b-559f-4fd7-a936-16d4681783b6 --path "$TARGET" --out "$TARGET/reports"

# or during review:
repolens review --path "$TARGET" --out "$TARGET/reports" --explain <fingerprint-or-occurrence>[,…]
```

Writes `reports/explain_<short>_<stamp>.md` with problem, impact, **actionable** solutions (symbol moves + import diffs when splitting), structure outline evidence, and a Mermaid diagram grounded in real symbols. Toggle: `[explain]` in config.

Progress (default on): phase lines + `… still waiting` heartbeats while the model runs (`-v` for detail, `-q` quiet, `--heartbeat 0` to disable). Diagrams never fail the command. A note about optional PNG/SVG only means image render was skipped — the Mermaid fence still works in GitHub / IDE preview.

For `heuristic.mega_file`, RepoLens feeds a **symbol outline** (classes/functions + line spans) so the model cannot invent `UI_module` / `IO_module`-style fluff; generic boilerplate answers are rejected and replaced with an outline-guided fallback.

## How do we reduce known LLM false positives for everyone?

Post-parse **FP calibrations** (default on) demote patterns such as list-form `subprocess` “command injection”, and a local-only UI data exposure that has no network or IPC path (`attack_surface=local_ui`). The same local-UI title is clustered across files. Toggle under `[deep].fp_calibrations` in config / `.repolens.toml` (e.g. `subprocess_list_not_injection = false`, or `local_ui_attack_surface = false`). Design:.

---

## What do report metrics mean? (confidence vs security)

**`Confidence` / gate confidence is not “% secure”, not an architecture grade, and not a cross-tenant percentile** (no “better than 73% of repos”). It is how sure RepoLens is that *this review package* (findings + coverage + scanners) is adequate for a gate-style decision. Models often self-report high numbers; Phase **5.1** recalibrates that with coverage penalties and adds band-specific metrics.

| Metric | Means | Does **not** mean |
|--------|--------|-------------------|
| **Gate confidence** | The lowest band score. Review completeness is a separate checklist fraction | App is 47% / 95% “secure” or well-architected |
| **Security audit confidence** | Honesty/completeness of the **P1 / `sec.*`** checklist + scanners, **reduced** when Critical/High **security** findings remain (P1 or `sec.*` / scanner cats) | A CleanVibes-style “% secure” posture score, or CVE completeness |
| **Reliability audit confidence** | Honesty/completeness of the **P2 / `rel.*`** checklist, minus open Critical/High in that band | “App is X% reliable” |
| **Architecture audit confidence** | Honesty/completeness of the **P3 / `arch.*`** checklist, minus open Critical/High in that band | The 1–10 architecture `scores` block |
| **Findings** | Items measured by a scanner or Fast Brain. The Findings total row is Security, Reliability, and Architecture added together | An open checklist question, or a model review note |
| **Critical / High / Medium / Low** | On a confirmed item, only Critical or High fails the release. Medium and Low do not. On a review note, the same word is the model's rank and does not fail the release | A High or Medium review note, or a confirmed Medium, as a failed gate |
| **Same issue, counted once** | Shown when a confirmed Critical or High item is still in the report and scanners reported it more than once, e.g. `2 extra reports of issues already counted above`. Omitted when Critical and High are empty | Model notes, ignored findings, a second severity total, or a leftover tally with nothing left above |
| **Suppressed** | Findings excluded by `.repolens-ignore` or an inline disable, kept for the audit trail | A finding that still blocks the gate or appears in Plan to fix |
| **Why a score is low** | For a band or the gate under 70%: the missed checklist ids and the Critical/High findings that were subtracted | Medium/Low findings, or a “% well architected” grade |
| **Review questions** open / tied / measured / review note / out of scope | Each security, reliability, and architecture question, and how it was closed | Treating an open question as a defect in the code |
| **Theme breakdown** | The same three results per product theme, plus finding counts | “% clean” per theme |
| **Duration** | Wall-clock for the whole command | Per-pass LLM time alone |

### Robust-product FAQ (INCOMPLETE, presets, “not % secure”)

- **What does `AI DEEP AUDIT: INCOMPLETE` mean?** One or more deep passes could not package their answer (timeout, transport error, or JSON that failed even the one micro-repair). The affected band shows **UNVERIFIED**, not `0%`. The **deterministic gate** (scanners + Fast Brain) is scored separately, so a healthy P1/P2 plus a broken P3 leaves the gate verdict unchanged. Re-run just the failed pass with `--resume --retry-pass p3`, or raise `--timeout`.
- **Why is INCOMPLETE not “architecture 0% quality”?** `0%` says the checklist was answered and found badly wanting. INCOMPLETE says nothing was verified. Treat it as “unknown, retry”, never as a poor architecture grade. Only an answered band with open Critical/High findings or missed checklist ids lowers its percentage.
- **Is any of these numbers “% secure”?** No. Gate and band confidence rate how adequate the *review package* is (checklist coverage, scanners ran, open Critical/High). They are not a security score, not a CVE-completeness claim, and not a percentile against other repos.
- **Do findings from packaging, not code, zero the gate?** They should not. A null `codeExample`/`impact` on a High finding is filled with a “verify manually” placeholder instead of degrading the pass; only genuinely unparseable output degrades. 
- **Which preset do I want?** `--preset pr` = scanners-only, no LLM (add `--ci --fail-on HIGH` yourself); `--preset changed` = `--git-diff auto --deep`, 900 s; `--preset release` = `--full --full-audit --deep`, 3600 s. Explicit flags override the preset. Recipes: [Two-Lane speed FAQ](#what-is-a-fair-dogfood-recipe-for-two-lane-speed).

### Review questions

Deep mode asks the model (plus heuristics) to close each question (`sec.*`, `rel.*`, `arch.*`). The Markdown section **Review questions** lists only the open rows as a checklist. The other groups name how a question was closed:

| Result | Meaning | What you do |
|--------|---------|-------------|
| **Open** | No finding and no measured fact | This is the remaining checklist. One open question lowers its band by 4 points |
| **Tied to a finding** | A finding covers the question | Open that finding. The line names the title, the band, and the seriousness |
| **Closed by a measurement** | A scanner or Fast Brain fact closes the question | Nothing. The stored note is the fact |
| **Closed by a review note** | The model wrote a clean bill, such as “No concurrency issues detected” | The note does not ask for a fix. It still appears as a review-note card |
| **Out of scope** | The model wrote that the question does not apply to this repository | Read the `Model:` line. `arch.scores` is the one row that starts `Measured:` |

The stored field `priority` stays `P1`, `P2`, or `P3`. The report prints Security, Reliability, and Architecture. The model still writes `coverage:<id>: N/A — <fact>` for out of scope. “Not reviewed” leaves the question open.

### Declarative coverage seeds (`[coverage]`)

Projects may declare standing audit notes in `.repolens.toml` under nested tables `[coverage.na]` and `[coverage.covered]` (id → reason string). These load from the project file **without** `--trust-project-config` (same trust model as `[deep]`).

| Rule | Behaviour |
|------|-----------|
| Purpose | Honest project audit declarations for checklist ids the team has already reviewed out-of-band |
| Lazy N/A | Still rejected (e.g. “not reviewed” → **missed**) |
| Findings win | An issue for an id overrides a seed N/A or covered note |
| Report | Seed strings appear in **Theme Breakdown Notes** in the Markdown report |

Example:

```toml
[coverage.na]
sec.xss_csrf = "Native desktop app; no web/DOM attack surface"

[coverage.covered]
sec.injection = "Audited: no SQL or shell=True sinks in reviewed pack"
```

### How the % numbers are calculated (Phase 5.1)

Implementation: `src/repolens/metrics.py`.

1. Each deep pass returns a **base confidence** (model self-score for that pass).  
2. **Band audit %** (security / reliability / architecture) starts from that pass’s base, then:
   - **−4** per **missed** coverage id in that band (`sec.` / `rel.` / `arch.`), capped at −40  
   - **−3** per **invalid/lazy N/A** remapped to missed in that band, capped at −30  
   - Security only: **+5** if every requested scanner status is `ran`  
   - **−20** per open Critical and **−10** per open High attributed to that band (caps −60 / −50)  
3. **Gate confidence** = **minimum** of (ran pass bases + scored band audits), then apply the same missed / invalid-N/A penalties **globally** (only for ids in scored bands), clamp 0–100.

Worked sketch (numbers like a local deep `review` on RepoLens itself):

- Security audit **100%** — P1/`sec.*` checklist looked complete, scanners all ran (+5), and **no** Critical/High counted as *security* (P1 or `sec.*`). High findings tagged `rel.*` or `arch.security` with priority P2 do **not** reduce the security band.  
- Reliability **55%** / architecture **67%** — lower because of missed ids and/or Critical/High in those bands (e.g. High `rel.error_recovery`).  
- Gate **47%** — pulled down by the **weakest** of those scores, then any global missed-id penalty (here: 2 missed → up to −8).

So: **high security audit + low gate** is normal when reliability/architecture (or coverage misses) are the weak link — gate is deliberately the “can I trust this package?” floor, not a security grade.

### Vacuous pass confidence floor (deep mode, #21)

Deep mode asks each LLM pass for a self-reported **confidence** (0–100). That number feeds gate and band audit % alongside coverage penalties.

**Why gate 0% on a clean repo?** Under the old prompt contract, confidence read as “certainty in reported issues”. Models often returned schema-valid empty packs (`issues: []`, `confidence: 0`) on genuinely clean passes — consistent with the old wording but wrong for **package adequacy** when the checklist is complete and scanners ran.

**New empty-pack meaning (FR0):** Prompts now say that when `issues` is empty, confidence should rate certainty that the examined scope is **free of in-band issues** (0–100). A high-confidence empty array after a thorough review is valid.

**Defensive floor (FR1):** Stubborn models may still emit `0`. RepoLens can substitute a **vacuous pass confidence floor** on eligible empty passes before band maths run (config `[deep] vacuous_pass_confidence_floor`; omit/`None` = auto):

| Condition | Auto floor (per eligible pass) |
|-----------|--------------------------------|
| Configured scanners all **`ran`** | **75** |
| Otherwise | **55** |
| Config `= 0` | Off (no substitution) |
| Config `1–100` | Pin to that value |

After flooring, the usual **+5** security bonus when scanners all ran still applies → security audit **80**, reliability/architecture **75**, gate **75** on a clean LogViewer-class package (no Critical/High penalties).

**When flooring does *not* apply** — durability notes use a fixed skip-reason enum (one note per candidate pass, highest-priority reason wins):

| Skip reason | Meaning |
|-------------|---------|
| `pass_degraded` | Transport error, timeout, or schema repair failure |
| `no_analysis_evidence` | Stub JSON / raw response too short (&lt; 100 chars) — **project `[coverage]` seeds alone do not satisfy this** |
| `checklist_incomplete` | Missed coverage ids or invalid/lazy N/A on scored bands |

**Scanners-all-ran** is a **global pipeline integrity** proxy (every configured scanner completed), **not** proof that Semgrep validated P2/P3 content. Flooring means “this review package looks adequate for a gate decision”, not “% secure”.

**CI vs confidence gates:** `--fail-on` gates on **finding severity** (e.g. `HIGH`), not on confidence %. Dual-review-style **confidence** gates in consumer pipelines often want **≥70**; a floored clean package lands at **75** gate — adequate for that bar, separate from `--fail-on`.

Design:.

### Core vs Extended themes (Phase 5.2)

Deep reports include a **Theme breakdown** section:

| Pack | When shown | Examples |
|------|------------|----------|
| **Core** (18) | Every deep `review`; `sentinel` shows Core **P1 / `sec.*`** only | Structure & size, duplication, secrets hygiene, injection, auth, TLS, `rel.*` reliability themes |
| **Extended** (~19) | `--full-audit` (else omitted from the table; honest N/A when out of scope) | Database, a11y, observability, IaC, privacy/PII, build/release integrity |

Heuristics (mega-files, sibling duplication, gitignore/secrets, CI gaps, …) map into theme finding counts. Deprecated ids such as `sec.secrets` / `sec.deps_config` alias to the new theme ids so older N/A notes still resolve. Themes are **not** a substitute for Semgrep/OSV/gitleaks/CodeQL.

Design: phase-5.2-theme-coverage-and-report-breakdown.md · phase-5.1-deep-hardening.md. Config: `[deep]` (`enabled`, `chars_per_pass`, `mega_file_lines`, `mega_file_exclude_globs`, `skip_paths`, `dspy_program`). `dspy_program` is a compiled instruction file or a directory of `p1.json`, `p2.json`, `p3.json`, and `coverage.json`. `scripts/dspy_compile.py` writes that file. A live compile uses the model already in your config and needs `dspy` installed by hand. A review does not import DSPy. A project `.repolens.toml` cannot set that path unless `--trust-project` is on. `skip_paths` adds trees on top of the defaults (`bin/`, `gen/`, `test_output/`, `out/`, `*.mcgen`). Inventory, Fast Brain, and scanners honor that list. `repolens setup` writes detected editor and vendor trees into the project file. It also reports missing `docs/PRODUCT.md`, `docs/DESIGN.md`, and `docs/THREAT_MODEL.md`. Those files are optional. `docs/SECURITY.md` is the page for reporting a vulnerability, not the threat model.

**Rules** load by **id** from a registry (project `.repolens/rules/` → user config → packaged defaults)—not hard-coded Markdown paths on the author’s machine. Override a rule with `.repolens/rules/<id>.md`.

If the model returns invalid JSON, RepoLens still writes a report (scanners + heuristics + any salvageable issues) and exits **0**.

**Cloud tip (Phase A + Phase 8/9):** OpenAI / Anthropic / DeepSeek / `openai_compatible`, named aliases (`groq`, `mistral`, `openrouter`, `azure`, …), and natives **`gemini` / `vertex` / `bedrock`** use the **same `--deep` pipeline** as Ollama — provider choice is quality/cost/privacy, not a separate review path. Pick via `repolens init --provider …`. Heartbeats stream completion chars for all of these (Ollama also shows `/api/ps` load). See [setup-ai-and-scanners.md](./setup-ai-and-scanners.md).

Guided wizard: `./scripts/repolens-guided.sh` prompts for deep (default **Y** on review / full-audit).

---

## Do I need `--full-audit` every time? (review profiles)

**No.** Full audit runs deep P1→P2→P3 with the full architecture checklist — often **≥1 hour** on a 32B local model and a ~200-file pack. That is expected, not a hang. Use profiles:

| Goal | Suggested command | Typical cost (32B local) |
|------|-------------------|--------------------------|
| Fast SCA + heuristics | `repolens review --scanners-only …` | Seconds |
| Pre-push / iteration (git change-set) | `repolens review --git-diff auto --deep --deep-passes 1 …` | 1 band × touched files |
| Day-to-day fingerprint delta | `repolens review --changed --deep …` | Often skips LLM if no delta |
| Normal dual review | `repolens review --deep …` (no `--full`) | Up to 3 passes; pre-flight estimate printed |
| Milestone / release | `repolens review --full --deep …` or `--full-audit` | Often **≥1 h** on local 32B |
| Thin single-shot | `repolens review --no-deep …` | 1 LLM call (weaker coverage) |

**Cost knobs (#15):** `--deep-passes N` (or `[deep] max_passes`) caps band passes; invalid JSON gets **one** micro-repair then degrades (count in report as `llmRepairAttempts`). Build dirs like `target/`, `node_modules/`, `reports/`, `.repolens/`, and editor trees like `.obsidian/` are ignored so cold-cache inventory does not inflate Fast Brain. Pre-flight **Slow Brain estimate** is a coarse lower band — local 32B often spends many minutes on prompt evaluation before the first token (LogViewer dogfood: 7 files × 1 pass ≈ 30 minutes wall-clock on `qwen2.5-coder:32b`).

**`--changed` vs `--git-diff` (#16):** `--changed` = SQLite fingerprint delta since last sync. `--git-diff [base|auto]` = git branch/worktree delta and **restricts** the Slow Brain pack to that intersection (scanners + Fast Brain stay whole-tree). Do not conflate them. Change-set deep complements a human/agent dual-review gate — it focuses the LLM on files you touched; it does not replace gate honesty.

To check the **security audit confidence** fix without a 40‑minute full audit: run **`sentinel`** (or `review --deep-passes 1`).

---

## Which model should I use? (quality vs time vs machine)

The measured recommendation is added to this repo after the local-versus-BYOK benchmark. Until those two rows exist, this section says what fits a machine and what a run has been seen to cost. It does not name a winner. The pair under measurement, and the rule for writing that recommendation, are in [benchmark.md](./benchmark.md).

Apple Silicon is strong for a local model. Unified memory and model size dominate wall time. Setup for a cloud key or for Ollama is in the [setup guide](./setup-ai-and-scanners.md).

### Runtime estimates by provider class

Order-of-magnitude for a **~100–200 file** Slow Brain pack (not a SLA, and not the recommendation). `repolens plan` prints a coarse pre-flight estimate for the current tree.

| Provider class | Typical deep wall clock | Cost shape | Fits when |
|----------------|-------------------------|------------|-----------|
| **Cloud BYOK** (Bedrock / Vertex / Gemini / Anthropic / OpenAI / Groq…) | Often **tens of minutes** (tokens + multi-pass); not a hard “5 minutes” for every repo | API $/token; stays in *your* cloud account | You bring a key and the prompt may leave the machine |
| **Local Ollama 14B–32B+** | Often **1–3+ hours** on mid laptops; high-end Apple Silicon still often **≥1 h** for full deep | Electricity / GPU time; no cloud egress | The model stays on the machine and the RAM below can hold it |
| **Local Ollama 7B** | Faster on the same pack | Same | The machine has about 16 GB or less |
| **`--preset pr` / `--scanners-only`** | **Seconds–minutes** | Free (local tools) | The run should not call a model |

`repolens plan --path .` (or a dry pre-flight on `review`) surfaces pack size and a lower-band Slow Brain estimate.

| Setup | Speed seen | Memory |
|-------|------------|--------|
| Cloud Claude / GPT / Gemini / Bedrock / Vertex | Minutes–tens of min | The provider's machines. Same `--deep` pipeline |
| Local **32B+** coder (e.g. `qwen2.5-coder:32b`) | Often ≥1 h for a full deep pack | About 24–48 GB unified memory |
| Local **14B** | Medium–slow on the same pack | About 16–24 GB |
| Local **7B** | Faster on the same pack | About 16 GB or less |
| `--scanners-only` / `--preset pr` | Seconds–minutes | No model |

**What fits in memory**

| Machine RAM (unified / system) | A model that fits |
|-------------------------------|-------------------|
| ≤16 GB | A 7B model, or a cloud key. A 32B model needs more memory. |
| 24–36 GB | A 14B model. A 32B model fits a short pack. |
| 48 GB+ (e.g. high-spec M4) | A 32B model. A large pack still takes 30–60+ minutes. |

Guided script warns when a large model is paired with a likely full pack. Timeouts: 7B ~900s, 14B ~1800s, 32B ~3600s per HTTP call (see guided helpers).

---

## What does “still waiting” mean during a deep pass?

Today each LLM pass is a **blocking HTTP** request (not token-streaming yet). The heartbeat shows:

- which deep pass (p1/p2/p3) and model/provider  
- prompt size / file count / coverage ids  
- for Ollama: best-effort `/api/ps` (model loaded / idle)  

It does **not** yet show “% tokens generated”. Streaming progress is a follow-up improvement.

---

## Why did I get `LLM … timed out`?

The HTTP wait for one model call expired (old default was **120s**; Ollama now defaults to **900s**). Local 7B models on large prompts often need longer.

```bash
repolens init --provider ollama   # refreshes config incl. timeout_seconds=900
repolens review --path "$TARGET" --out "$TARGET/reports" --timeout 1800 --verbose
# or narrow: --mode diff --since HEAD~20
# or skip LLM: --scanners-only
```

Also set `timeout_seconds` in `~/.config/repolens/config.toml` or `export REPOLENS_TIMEOUT=1800`.

---

## Why does `repolens review` look stuck? How do I see progress?

Full LLM reviews (especially local Ollama) can take minutes with little network activity. By default RepoLens prints phase lines (`Inventory` → `Scanners` → `LLM` → `Writing report`) and a heartbeat every **15s** while waiting on the model.

| Flag | Effect |
|------|--------|
| *(default)* | Phase lines + LLM spinner (TTY) + heartbeat |
| `--verbose` / `-v` | Extra detail (file sample, per-scanner status, prompt size) |
| `--heartbeat 30` | Change heartbeat interval (seconds) |
| `--heartbeat 0` | Disable heartbeats (phases still print) |
| `--quiet` / `-q` | Hide progress (summary/report paths still print) |

---

## I already use Ollama — why do I still need `repolens init`?

RepoLens does **not** auto-select a provider. `repolens init --provider ollama` writes your user config and sets `model` from **`ollama list`** (first installed model) unless you pass `--model`.

```bash
ollama list
repolens init --provider ollama
# or: repolens init --provider ollama --model qwen2.5:7b
repolens setup --path .
repolens review --path .
```

If the user config already exists, `init` asks whether to override it and shows the current answers.

A 404 from the provider usually means the config model name is not installed — fix with `--model` matching `ollama list`, or `ollama pull …`.

Full steps: [setup-ai-and-scanners.md](./setup-ai-and-scanners.md#option-b--local-ai-on-your-computer-eg-ollama) · walkthrough: [try-on-your-repo.md](./try-on-your-repo.md).

---

## What are `[dev]` and `[scanners]`? Where do they live?

They are **install options for the RepoLens tool**, not configuration for each repository you analyse.

- **Defined in:** [`pyproject.toml`](../pyproject.toml) → `[project.optional-dependencies]` in the **RepoLens** repo  
- **Used when:** you run `pip install -e ".[dev]"` (or `repolens-audit[scanners]` from PyPI/git)  
- **Not required in:** `acme-api` or any other target of `repolens review --path …`

| Extra | Packages | Notes |
|-------|----------|-------|
| `dev` | pytest, pytest-cov, ruff, mypy | For developing / dogfooding RepoLens |
| `scanners` | semgrep only | gitleaks + osv come from `repolens plugins install` |
| `local-ml` | sentence-transformers | Opt-in local learning |

Full table and examples: [install-extras.md](./install-extras.md).

---

## Do I need an AI API key? Is RepoLens self-sufficient?

**Short answer:** For the full dual review (natural-language findings + code-example fixes), RepoLens needs **a model**. That can be a **cloud API key you bring** or a **local model** (e.g. Ollama). It does **not** ship with a built-in hosted AI key.

| Setup | AI key? | Works offline? | What you get |
|-------|---------|----------------|--------------|
| Cloud LLM (OpenAI, Anthropic, DeepSeek, …) | **Yes** — your key in env/config | No (calls provider) | Full `review` / `sentinel` / `architecture` |
| Local LLM (Ollama or compatible) | **No** cloud key | Yes (after model download) | Same modes, data stays on your machine except what you choose to send nowhere |
| Scanners only (Phase 3) | No | Mostly yes* | Secrets / SAST / CVE lists — **not** full architecture narrative |
| Playbooks in an LLM chat today | Uses that product’s AI | Per that product | Same playbooks, no RepoLens CLI yet |

\*CVE DBs may need periodic updates.

**Self-sufficient?**  
- **Slim default CLI:** not by itself — BYOK or local model.  
- **Privacy-sensitive / air-gapped:** use **local LLM + optional local scanners**.  
- RepoLens never embeds a shared vendor API key.

Keys stay in environment variables or your config secret references — **never** in git or report files. 

**Concrete setup steps:** [setup-ai-and-scanners.md](./setup-ai-and-scanners.md).

---

## What languages does RepoLens support?

Two different questions—answered separately.

### 1) Languages of **projects you review** (targets)

RepoLens is **source-agnostic**: if it is text in a git tree, the LLM playbooks can review it. Quality and heuristics are **tiered**:

| Tier | Languages / ecosystems | What you get |
|------|------------------------|--------------|
| **First-class (Phase 1–2 focus)** | **JavaScript / TypeScript**, **Python**, **Go**, **Java / Kotlin**, **C#**, **Ruby**, **PHP**, **Rust**, **Swift** | Strong playbook examples, common framework patterns (React/Next, Django/Flask/FastAPI, Spring, Rails, Laravel, etc.), clearer code-example fixes |
| **Supported well** | **Shell**, **Terraform / OpenTofu**, **Kubernetes YAML**, **SQL**, **Dart/Flutter**, **C / C++** | Solid security & config review; architecture depth varies by project shape |
| **Best-effort** | Any other text language (Scala, Elixir, Haskell, R, MATLAB, …) | Generic secure-coding + architecture questions; fewer idiomatic examples |
| **Out of band** | Pure binaries, minified bundles, huge generated assets | Skipped or size-capped; not treated as primary review surface |

**Infrastructure-as-code and config** count as first-class security surface: `.env*` (never commit secrets), Dockerfiles, CI YAML, cloud templates, `package.json` / `pyproject.toml` / `go.mod`, etc.

Hugging Face repos (models/datasets/Spaces) are reviewed as **git content** (code, configs, cards)—not as model weights inside the CLI.

### 2) Language the **RepoLens CLI** is written in

**Python 3.11+** (decision locked in Phase 0). Install target: `pipx` / `uv` / PyPI as `repolens`. 

---

## When scanning, what extra libraries are required? Can you build them in?

### Always required (Phase 1)

| Piece | Bundled with `pip install repolens-audit`? |
|-------|--------------------------------------|
| Python package deps (`typer`, `httpx`, …) | **Yes** |
| Playbooks | **Yes** |
| **Git** on PATH | **No** — use your system Git |
| LLM provider (cloud key or local Ollama) | **No** — you supply |

### Optional security scanners (Phase 3 — shipped)

| Tool | Purpose | Default install? |
|------|---------|------------------|
| gitleaks | Secrets | **Optional** — PATH or `repolens plugins install` |
| Semgrep | SAST / pattern rules | **Optional** — PATH, cache venv, or `.[scanners]` |
| OSV-Scanner | **CVE** / dependency vulns | **Optional** — PATH or plugins install |
| pandoc | PDF export | **Optional** |

**Can we build them in?**  
Use `repolens plugins install …` (consent download) or `pip install "repolens-audit[scanners]"` for Semgrep via pip — large native scanners stay out of the slim default wheel. Missing scanners never break the LLM review path unless you pass `--require-scanners`.

Guide: [scanners.md](./scanners.md). Private registries use `TRIVY_USERNAME` / `TRIVY_PASSWORD` or `TRIVY_REGISTRY_TOKEN` in the environment, never in TOML.

### Why not just `semgrep && trivy && gitleaks`?

A shell script gives you disconnected JSON dumps, duplicated CVEs, no
cross-tool dedupe, no import-graph cyclicity, no Critical/High remediation
examples, and no unified `--fail-on` confidence gate. RepoLens merges
scanner evidence into one prioritized P1→P2→P3 decision; use
[`--import-sarif`](./scanners.md#import-third-party-sarif-codeql-sonar-eslint-)
to fold CodeQL/Sonar/ESLint SARIF into the same gate report.

See competitive landscape and the Semgrep vs CodeQL study (#93): keep both as evidence; RepoLens does not pick a SAST winner.

### Air-gapped Ollama vs private BYOK?

**Fast Brain** (heuristics, grimp, scanners) runs on ordinary hardware in
seconds. **Slow Brain** deep review needs a capable model. A private
cloud key (Bedrock / Vertex / Gemini / Anthropic / OpenAI…) keeps the
prompt in that account and has been seen at **tens of minutes**, not a
hard five-minute SLA. Local Ollama typically wants **14B–32B+** (slow or
out of memory on thin laptops) and keeps the model on the machine. Which
of those to run is written after the benchmark, in
[benchmark.md](./benchmark.md).

Air-gap is *enabled* by Ollama — not “full deep audit instantly offline
on every machine.” See [runtime estimates by provider class](#runtime-estimates-by-provider-class).

---

## How do OWASP / CVE / security audits work?

RepoLens uses **layers** — different tools for different jobs:

| Layer | Question it answers | How |
|-------|---------------------|-----|
| **LLM + `sentinel` / security playbook** | “What OWASP-*style* issues appear in *this* code, with fixes?” | Heuristic review; tags CWE/OWASP categories when possible |
| **Secret scanner** | “Are live credentials in the tree?” | gitleaks (`--scanners` / plugins) |
| **SAST** | “Do known bad patterns match?” | Semgrep (`--scanners` / plugins) |
| **CVE / SCA** | “Are dependencies known-vulnerable?” | OSV-Scanner and/or Trivy (`--scanners` / plugins) |
| **SBOM / licenses** | “What is in the inventory?” | Trivy CycloneDX (`[scanners] sbom` / `licenses`) when Trivy is installed |
| **Your CI** | “Is this enforced on every PR?” | Dependabot, CodeQL, Snyk, etc. — we *call out gaps*, we don’t replace them |

**Important:** The LLM layer is **not** a CVE database and **must not** invent a dependency graph or claim reachability from lockfile reading. Vulnerable package / CVE facts come only from scanner JSON (OSV/Trivy). For audit-grade **CVE** lists and SBOM artifacts, enable those scanners (or your existing SCA in CI). “OWASP compliant” is not a certification we stamp; we **align findings** to OWASP Top 10 / CWE and recommend deterministic scanners for evidence packs.

### Reachability (Phase 6.9 honesty)

RepoLens does **not** ship Snyk-class call-graph reachability. Free scanners rarely expose a true “hits production” bit; when they do not, we never invent one.

What we do (best-effort):

- Surface **scanner-owned** SCA fields (package, installed/fixed version, advisory id)
- Optional **usage hint**: does the package name appear in project source (import/require/text)? Labelled explicitly as *not reachability*
- Near-duplicate **clustering** to reduce noise
- Opt-in `--verify-findings` / `[deep].verify_findings`: re-check Critical locations; failures only annotate — they never block the report

Turn hints/clustering off with `[deep] usage_hints = false` / `cluster_duplicates = false`.

**Named checklist themes (Phase 6.5)** include SSRF, path traversal / Zip Slip, XXE, NoSQL injection, ReDoS, log injection, weak PRNG, JWT pitfalls, rate limiting, and supply-chain integrity — in addition to classic injection/XSS/secrets. Naming them does **not** claim CodeQL/Checkmarx rule parity.

### Domain packs (Phase 6.10)

Optional niche packs (e.g. `azure-sentinel` for Logic Apps / SOAR) are **off by default**. Enable with `--pack <id>` or `[packs] enabled = […]`. They add a playbook slice plus light heuristics; they do **not** replace Checkov/ARM-TTK and do **not** change core `repolens sentinel` when disabled. See [packs.md](./packs.md).

**Compliance overlays (#114):** `fintech` and `healthtech` are the same mechanism — enable with:

```toml
[packs]
overlays = ["fintech"]   # or healthtech; alias of enabled=
```

Namespaced checklist ids (`fintech.*`, `healthtech.*`). **Not** PCI / HIPAA / HITRUST certification — overlays complement scanners and human assessors (QSA / HIPAA).

### Monorepo / workspace graphs (#113)

`analyse_repo_graph` detects `pnpm-workspace.yaml`, npm `workspaces`, Cargo `[workspace]`, and `go.work`, then merges **package-level** dependency edges into the repo graph. **Python `grimp` remains the primary module graph**; workspace mode does not invent language-level imports for JS/Rust/Go source — it surfaces inter-package cycles declared in manifests so Turborepo/pnpm/Cargo/Go workspaces are not invisible.

### Docker image for locked-down CI (#116)

See [docker.md](./docker.md). Image `ghcr.io/vksvicky/repolens` ships pinned gitleaks/osv/trivy/semgrep for air-gap runners. Local `pipx` install remains the primary zero-infra path.

---

## Can RepoLens learn from my repo with ML? Is that local?

**Yes (Phase 4 — shipped), local-first and opt-in.** See [local-learning.md](./local-learning.md).

| Behaviour | Detail |
|-----------|--------|
| What | Optional local index/embeddings + preference memory (dismissed false positives, ignore paths) to improve later reviews |
| Where | On **your disk** (e.g. `.repolens/` or user cache) |
| Upload to RepoLens? | **No** — the CLI has no RepoLens training cloud |
| Notice | First enablement shows an explicit consent message |
| Default | **Off** until you accept |
| Cloud LLM caveat | If you still use a **cloud** API key, **excerpts may go to that provider**; local learning does not remove that. Use Ollama for fully local prompts |

Disable by config or deleting `.repolens/`. 

---

## Is it safe to review untrusted repositories?

RepoLens reads source from `--path` and may send excerpts to your configured LLM. Project `.repolens.toml` **cannot** override `provider`, `base_url`, or `api_key_env` unless you pass `--trust-project-config`. Put provider settings in `~/.config/repolens/config.toml` or `REPOLENS_*` env vars. Symlinks and report paths that escape the project root are skipped/rejected.

## What tools and libraries does RepoLens integrate with?

### Required to run full reviews (Phase 1)

| Tool | Role |
|------|------|
| **Git** | Local repos, remotes, diff/`--since` |
| **An LLM provider** | Cloud BYOK **or** local (Ollama) |
| **Python 3.11+** | Runtime for the CLI |

### Optional durability plugins (Phase 3 — shipped)

| Tool | Role |
|------|------|
| **gitleaks** | Secret scanning |
| **Semgrep** | SAST / rule-based findings |
| **OSV-Scanner** | Dependency CVEs |
| **pandoc** | Markdown → PDF export |

See [scanners.md](./scanners.md).

### Explicitly *not* replaced

RepoLens complements—does **not** replace—**pytest/jest/etc.**, **CI**, **Dependabot/Renovate**, **CodeQL**, **Snyk**, or your hosting provider’s secret scanning.

RepoLens sits beside Checkmarx, Veracode, Fortify, Semgrep, Trivy, Checkov, GHAS, and ZAP. It does not replace them. 

### Hosting sources (Phase 2)

Details: [remote-sources.md](./remote-sources.md).

| Source | Support |
|--------|---------|
| Local path (`--path`) | Done (Phase 1) |
| Generic git URL (`--git-url`) | Done (Phase 2 MVP) |
| GitHub (`--github`) | Done (Phase 2 MVP) |
| Bitbucket (`--bitbucket`) | Done (Phase 2) |
| Hugging Face Hub (`--hf`) | Done (Phase 2) |

---

## Do I need the CLI to use RepoLens today?

No. Use the [playbooks](../playbooks/) with any LLM that can read your repo—see [using-playbooks.md](./using-playbooks.md).

---

## What is `repolens sentinel`?

Security-only mode (P1 playbook). One deep security pass (plus scanners/heuristics) — not a full dual review. Architecture / reliability audit % are **omitted** (N/A), not 0%. Gate confidence reflects the sentinel package only.

Reports are written as `gate_review_report_sentinel_YYYY-MM-DD_HHMM.md` so they do not overwrite a prior `review` report. Full dual review remains `repolens review`.

## Why do wait lines say “still waiting” for so long?

Local 32B models often spend minutes on **prompt evaluation** before the first output token. Heartbeats stream completions and show **chars/chunks received** (plus Ollama `/api/ps` when local). Until the first token arrives, “waiting for first token (prompt still evaluating)” is expected — not a hang.

Each report also records **Duration** (wall clock for the whole command).

## Which BYOK / cloud providers are supported?

| `repolens init --provider` | Key env | Transport | Streamed wait UX |
|----------------------------|---------|-----------|------------------|
| `openai` | `OPENAI_API_KEY` | OpenAI chat completions | Yes |
| `anthropic` | `ANTHROPIC_API_KEY` | Anthropic Messages API | Yes |
| `deepseek` | `DEEPSEEK_API_KEY` | OpenAI-compatible | Yes |
| `gemini` | `GEMINI_API_KEY` | **Native** Generative Language SSE (Phase 9) | Yes |
| `vertex` | `VERTEX_ACCESS_TOKEN` (+ project) | **Native** Vertex AI SSE (Phase 9; optional `[vertex]` ADC) | Yes |
| `bedrock` | `AWS_ACCESS_KEY_ID` (+ secret/region) | **Native** Bedrock Converse stream (Phase 9) | Yes |
| `groq` / `mistral` / `openrouter` / `together` / `fireworks` | Host-specific (`GROQ_API_KEY`, …) | OpenAI-compatible (Phase 8 alias) | Yes |
| `azure` / `azure_openai` | `AZURE_OPENAI_API_KEY` | OpenAI-compatible; **`--base-url` required** | Yes |
| `openai_compatible` | `REPOLENS_API_KEY` | Your `--base-url` (LM Studio, vLLM, …) | Yes |
| `ollama` | _(none)_ | Local OpenAI-compatible | Yes + `/api/ps` |
| `none` | — | No LLM | N/A |

**Phase 9 natives:** `gemini` (AI Studio key), `vertex` (GCP project + access token or `[vertex]` ADC), `bedrock` (AWS keys + region). Prefer native `gemini`/`vertex` over Google’s OpenAI-compatible gateway unless you specifically need that shape. See [setup-ai-and-scanners.md](./setup-ai-and-scanners.md).

---

## Corporate CI/CD & delivery (Phase 7)

**Where do I start?** [ci.md](./ci.md) — GitHub Action and Bitbucket first; then Jenkins, CircleCI, and GitLab CI recipes under *Corporate CI (Phase 7)*.

| Question | Short answer |
|----------|----------------|
| How do I fail the build? | `--fail-on HIGH` (or Action `fail-on`); exit code `1` when the threshold is hit. Prefer `--ci` so **scanner** findings gate the build. |
| Should I run `--deep` on every PR? | No. Use `--ci` triage / scanners for PRs; reserve full deep for scheduled or release audits. |
| Adaptive cache on ephemeral runners? | Default **`[adaptive] enabled = false`** (or wipe `.repolens/`). Optional: restore `.repolens/repolens.sqlite` keyed by **repo + branch** only — never share across unrelated repos. |
| Can RepoLens email me? | No SMTP server in RepoLens — use Jenkins/GitLab plugins or a corporate relay; attach `gate_review_report_*.md`. |
| Slack / Teams? | Webhook with **summary counts + artifact link only** — never code dumps or secrets ([ci.md](./ci.md)). |
| Dashboard / DefectDojo? | Ingest `FindingReport` JSON and/or anchored SARIF; RepoLens does **not** host a SaaS UI. |
| Push protection vs RepoLens? | Forge **secret push protection** blocks pre-receive secrets; RepoLens audits **landed / PR** code in CI. Use both. |
| Cloud LLM in CI forbidden? | `--scanners-only`, or Ollama on a private runner. |

---

## Will RepoLens auto-push my code?

No. It produces reports and exit codes. Git push stays under your control.

---

## How do I get the full gate report as one HTML file?

After a review has written the Markdown and JSON pair, pick the run by its stamp:

```bash
repolens export reports/gate_review_report_review_YYYY-MM-DD_HHMM.md \
  --report-html reports/gate_review_report_review_YYYY-MM-DD_HHMM.html
```

The `.json` sibling must sit next to the Markdown. A directory argument uses the newest `gate_review_report_*.json` in that directory. The page embeds its style, does not call the network, and does not need pandoc. It is the full P1–P3 report. The two-page board summary and `repolens view` stay separate.

`./scripts/selfdog-review.sh` opens a menu. Choice `1` or `full` reviews Security, Reliability, and Architecture. The script runs `repolens init` when the user config is missing, then `repolens setup`. The model sees the git change set, and the scanners honor the project skip list. With no change set, the model sees the whole tree. When the change set exists, the terminal and the report include What breaks: callers, files that usually change with it and are missing, and tests that import it. That is part of `full` and `changed`. It is not a separate menu row. `whole` leaves it out. Choice `3` or `changed` is Security only. Choice `7` or `whole` reviews all three bands on the whole tree. The terminal prints the verdict once: what to fix, the three areas, and whether the release gate failed. The page keeps the longer readings. Choice `2` or `./scripts/selfdog-review.sh html <report.md>` does only that step for a run you already have. Choice `6`, or `./scripts/selfdog-review.sh explain <report.md>`, adds `--explain`. That puts the current code beside the recommended change and does not call the model. The summary and the report open with a reading for each audience. Everyone can tell whether to call the code good. Leadership and non-technical readers see what was confirmed and what the model asked a person to read. Product sees Security, Reliability, and Architecture with a next step. Architects see those as the P1, P2, and P3 sections. Developers see each item, its file, how serious it is, and whether it is confirmed or a review note. The JSON `brief` object carries the same readings. The release gate still fails only on a confirmed critical or high item.

`--report-html` cannot be combined with `--evidence-pack`, `--executive-summary`, `--pdf`, `--gitlab-codequality`, or `--bitbucket-insights`. That combination exits 2. The HTML file is not added to the evidence zip.

## How do I get a board-ready 2-page summary?

```bash
repolens export reports/gate_review_report_review_….md --executive-summary --out reports/
# HTML: add --format html; PDF: add --pdf when pandoc is installed
```

Page 1 = traffic-light Security / Reliability / Architecture + gate status + debt signal.
Page 2 = top Critical/High in plain English + remediation burden band + attestation seal.
**Honesty:** gate % is package adequacy, not “% secure”; person-weeks are order-of-magnitude.

## How do I compare two audits for a client update?

```bash
repolens diff-audit earlier.json later.json --format md --out audit-diff.md
# or --format html
```

Sections: **Closed findings**, **New regressions**, **Debt drift** (cyclicity + complexity deltas).
Default CLI remains the Rich table; `--json` still works for automation.

## How do I build an M&A evidence pack?

After a review writes Markdown + JSON (+ SARIF/SBOM) under `--out`:

```bash
repolens export reports/gate_review_report_review_….md --evidence-pack --out reports/
```

Creates `repolens-evidence-<UTC>.zip` with deterministic member order: `audit.md`, optional `audit.pdf` (pandoc), `findings.json`, `findings.sarif.json`, `sbom.cdx.json` when present, `provenance.json` (git SHA, scanner digests, model, journal tip). Missing optionals are listed in `NOTES.txt` — not inventing empty SBOMs. The full gate HTML from `--report-html` stays outside this zip. `--evidence-pack` and `--executive-summary` can share one command. `--report-html` cannot.

## How do I export a PDF?

Prefer Markdown reports, then:

```bash
pandoc reports/gate_review_report_review_YYYY-MM-DD_HHMM.md -o report.pdf
```

or Print → Save as PDF from a Markdown preview.

---

## Is LLM-only review enough for production?

No. Use RepoLens as a due-diligence layer **plus** tests, CI, and mature scanners (CVE/SAST/secrets). See [phases.md](./phases.md) Phase 3 and the design note above.

## Does RepoLens export SARIF for GitHub / Sonar?

Yes (`--sarif`, Phase 6.4). Export is **anchored**: scanner locations are trusted; LLM/heuristic findings need a resolvable `anchorQuote` in the cited file. Unverified locations stay in Markdown/JSON only — never in SARIF — so GHAS highlighting is not fed hallucinated lines. See [ci.md](./ci.md#anchored-sarif--sbom-phase-64--62). **Inbound** SARIF from other tools: [`--import-sarif`](./scanners.md#import-third-party-sarif-codeql-sonar-eslint-) (companion gate; separate from `--fail-on` vs `--format md` reporting). AppCheck NG, OWASP ZAP, and Nuclei test the running application. RepoLens does not run them. A URL-only result is a confirmed finding labeled `(runtime)`.

## How do I re-check a single finding?

`repolens verify <stableId>` re-runs Fast Brain on that one file. It does not call the model, it does not run a scanner, and it does not rewrite the report. This is not `--verify-findings`. Exit 0 when the finding is gone, exit 1 when it is still present. Exit 2 refuses a review note, a runtime URL, a scanner finding, a check that spans multiple files, and a missing id.

## How do I stop the same finding failing every PR?

Use **Phase 6.7 suppressions**:

1. Copy the finding’s **Fingerprint** from the report (JSON: `stableId`).
2. `repolens feedback down <fingerprint> --reason false_positive --path .` (writes `.repolens-ignore`), **or** add an `[[ignore]]` table by hand.
3. For LLM/heuristic line noise only: `# repolens:disable-next-line` above the line (scanners still need an ignore entry).

Suppressed rows leave fail-on and SARIF, but stay listed under **Suppressed** in Markdown. See [rules.md](./rules.md#suppress-a-finding-so-it-stops-nagging-phase-67).

`feedback down` also logs local events used for soft FP calibrations (LLM/heuristic only). When the note has text, the newest notes are added to the next Slow Brain prompt, capped at 12 entries and 1,500 characters. Optional Critical consistency: `[deep].critical_consistency = "heuristic"` or `"llm"` (default off).

## Do you publish detection F1 / “beats Semgrep” numbers?

No as a marketing lead. Phase 6.6 leads with **remediation rate**, **MTTR**, and **suggested-fix apply %** — not synthetic F1 alone. Supporting readiness metrics: `repolens score-report path/to/report.json`.

## How do Critical/High suggested fixes show up on a PR?

On GitHub Actions (Phase 6.8), the RepoLens Action appends a **PR summary** to the job summary and emits `::error` / `::warning` annotations for Critical/High (with code examples in the summary). Locally: `repolens pr-summary --reports-dir reports`.

**Optional inline review comments (#29):** set Action input `pr-review-comments: true` or run `repolens pr-summary … --post-review-comments` on a `pull_request` job with `permissions.pull-requests: write`. Caps at **3** Critical/High comments; re-runs **edit in place** via a fingerprint marker (no comment spam). Lines not present in the PR diff are skipped. Default remains **off**.

RepoLens does **not** auto-commit fixes. See [ci.md](./ci.md#pr-suggested-fix-summary-phase-68).

## How does `--ci` triage routing work?

On PRs, prefer **`repolens review --ci --fail-on HIGH`** (Action `ci: true` by default):

1. Scanners run first (in parallel when multiple).  
2. If no scanner findings at the severity floor → **LLM is bypassed** (report still written).  
3. If there are hits → LLM runs on **hit files only** (not a full-repo deep).  
4. `--fail-on` gates on **scanner** findings; LLM/heuristic rows do not sole-fail the build.

Use full `--deep` for scheduled/release audits. See [ci.md](./ci.md) and phase-6.x §6.3.

## Can we use this in corporate CI/CD (Jenkins, email, dashboards)?

Yes — see **[Corporate CI/CD & delivery (Phase 7)](#corporate-cicd--delivery-phase-7)** and [ci.md](./ci.md). Pattern: run on the CI agent → archive `reports/**` → notify or ingest JSON/SARIF into *your* tools. RepoLens does not ship a hosted dashboard.

---

---

## How does RepoLens analyse a repository?

Pipeline diagrams stay with the maintainer. 

---

## Where is the roadmap?

[phases.md](./phases.md).

---

## Disclaimer (AI / LLM output)

**Short answer:** RepoLens may use AI/LLMs (plus heuristics and optional scanners). Treat every finding and suggested fix as **unverified**. The authors do **not** take responsibility for decisions or damage resulting from AI/LLM or tool-assisted output.

Every Markdown gate report ends with a **Disclaimer** section. In plain terms:

- Output can be incomplete, incorrect, outdated, or unsuitable for your environment.
- Software and reports are provided **as is**, without warranty.
- **You** remain solely responsible for review, validation, risk assessment, and what you ship.
- Authors accept **no liability** for loss, security incidents, or other consequences from reliance on that output.
- A RepoLens report is **not** a certification, penetration test, legal opinion, or paid professional audit.

This sits alongside the [MIT licence](../LICENSE) “AS IS” terms.
