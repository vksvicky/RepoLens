# RepoLens — Implementation phases

Track what is planned, in progress, and done. Update checkboxes as work lands.  
For release notes aimed at users, also update [CHANGELOG.md](./CHANGELOG.md).

**Product name:** RepoLens  
**Security-only mode:** `repolens sentinel`  
**Full review mode:** `repolens review` (P1 → P2 → P3)  
**Current phase:** Phases **0–9** + Waves **A–C** + Metis/Sonargraph thin lanes + parked [#92](https://github.com/vksvicky/RepoLens/issues/92)–[#96](https://github.com/vksvicky/RepoLens/issues/96) are **complete**. Package: **`repolens-audit==1.3.1`**, tag `v1.3.1`. `v1.3.0` stays published. Do not move `v1.3.0`, `v1.2.0`, `v1.1.1`, `v1.1.0`, or `v1.0.0`.  
**Active program:** none. [M1](https://github.com/vksvicky/RepoLens/milestone/1)–[M5](https://github.com/vksvicky/RepoLens/milestone/5) are done. [#163](https://github.com/vksvicky/RepoLens/issues/163), [#164](https://github.com/vksvicky/RepoLens/issues/164), and [#165](https://github.com/vksvicky/RepoLens/issues/165) shipped in `1.2.0`. Deferred: benchmark [#146](https://github.com/vksvicky/RepoLens/issues/146), [#147](https://github.com/vksvicky/RepoLens/issues/147), and [#153](https://github.com/vksvicky/RepoLens/issues/153).  
**Local UI calibrations:** [#91](https://github.com/vksvicky/RepoLens/issues/91) is done. A local-only UI exposure with no network or IPC path is demoted when the text names a widget. Bare "desktop" and "displays" do not demote. The same title clusters across files.  
**Feedback:** [Discussions](https://github.com/vksvicky/RepoLens/discussions) + [issue templates](https://github.com/vksvicky/RepoLens/issues/new/choose).

**CLI language:** Python 3.11+

| Phase / Track | GitHub | Status / Notes |
|---------------|--------|----------------|
| 5 / 5.1 / 5.2 | [#9](https://github.com/vksvicky/RepoLens/issues/9) / [#10](https://github.com/vksvicky/RepoLens/issues/10) / [#7](https://github.com/vksvicky/RepoLens/issues/7) | Closed |
| 6 / 6.x | [#2](https://github.com/vksvicky/RepoLens/issues/2) / [#8](https://github.com/vksvicky/RepoLens/issues/8) | Closed |
| **Wave A: Gate honesty interrupt** | [#13](https://github.com/vksvicky/RepoLens/issues/13) (umbrella) | **Done**, including #17b |
| ↳ Vacuous confidence floor | [#21](https://github.com/vksvicky/RepoLens/issues/21) | [x] Merged via PR #22 |
| ↳ Cross-source SCA dedupe (A1) | [#14](https://github.com/vksvicky/RepoLens/issues/14) | [x] Merged via PR #23 (+ Sourcery follow-ups #24/#25) |
| ↳ Gate UX & copy MVP (A2) | [#17](https://github.com/vksvicky/RepoLens/issues/17) | [x] Merged via PR #23; #17b done as [#91](https://github.com/vksvicky/RepoLens/issues/91) |
| **Wave B: Distribution & CI** | | **Done** |
| ↳ Phase 7: Enterprise CI/CD (B1) | [#3](https://github.com/vksvicky/RepoLens/issues/3) | [x] Closed — docs MVP + Sourcery follow-ups (#26/#31) |
| ↳ PyPI alpha (B2) | [#1](https://github.com/vksvicky/RepoLens/issues/1) | [x] Closed — `repolens-audit==0.1.0a1`; non-alpha **0.1.0** / **0.1.1** via [#88](https://github.com/vksvicky/RepoLens/issues/88) |
| **Wave C: Structure / Zügel-aligned** | [#18](https://github.com/vksvicky/RepoLens/issues/18) | **Done** — G0–G4 (umbrella closing) |
| ↳ G0 Fast Brain quality / DRY | [#33](https://github.com/vksvicky/RepoLens/issues/33) | [x] Merged via [PR #45](https://github.com/vksvicky/RepoLens/pull/45) |
| ↳ G1 Python import graph | [#34](https://github.com/vksvicky/RepoLens/issues/34) | [x] Merged via [PR #46](https://github.com/vksvicky/RepoLens/pull/46) |
| ↳ G2 Cyclicity ratchet | [#35](https://github.com/vksvicky/RepoLens/issues/35) | [x] Merged via [PR #48](https://github.com/vksvicky/RepoLens/pull/48) |
| ↳ G3 Graph-backed MCP | [#36](https://github.com/vksvicky/RepoLens/issues/36) | [x] Optional `repolens-mcp` — [PR #51](https://github.com/vksvicky/RepoLens/pull/51) |
| ↳ G4 Architecture DSL + weighted LLM | [#37](https://github.com/vksvicky/RepoLens/issues/37) | [x] `repolens.yaml` + FAS candidates — [PR #51](https://github.com/vksvicky/RepoLens/pull/51) |
| Docs: competitive note | [#28](https://github.com/vksvicky/RepoLens/issues/28) | [x] Sourcery/CodeRabbit vs gate — see repolens-vs-appsec-tools.md |
| 8 / 9 | [#4](https://github.com/vksvicky/RepoLens/issues/4) / [#5](https://github.com/vksvicky/RepoLens/issues/5) / [#58](https://github.com/vksvicky/RepoLens/issues/58) | Phase 8 done ([PR #51](https://github.com/vksvicky/RepoLens/pull/51)); Phase 9 Gemini + Vertex + Bedrock ([PR #52](https://github.com/vksvicky/RepoLens/pull/52) + #58) |
| Dogfood: 32B cost / change-set | [#15](https://github.com/vksvicky/RepoLens/issues/15) / [#16](https://github.com/vksvicky/RepoLens/issues/16) | **Done** ([PR #57](https://github.com/vksvicky/RepoLens/pull/57)); umbrella [#13](https://github.com/vksvicky/RepoLens/issues/13) closed |
| Deferred residuals | formerly [#11](https://github.com/vksvicky/RepoLens/issues/11) → [#92](https://github.com/vksvicky/RepoLens/issues/92)–[#96](https://github.com/vksvicky/RepoLens/issues/96) | **Closed** — heuristics, Semgrep–CodeQL note, Trivy registry matrix, multi-lang graph, strict DSL |
| Design principles (DRY/KISS/SOLID) | [#62](https://github.com/vksvicky/RepoLens/issues/62)–[#64](https://github.com/vksvicky/RepoLens/issues/64) | Themes + scorecard legend + graph DIP copy |
| SARIF CI ergonomics | [#65](https://github.com/vksvicky/RepoLens/issues/65) / [#66](https://github.com/vksvicky/RepoLens/issues/66) | `--require-sarif-import` + companion recipes |
| Complexity + cognitive + AI | [#67](https://github.com/vksvicky/RepoLens/issues/67)–[#74](https://github.com/vksvicky/RepoLens/issues/74) | **Closed** — Fast/Slow Brain MVP (complexity-and-cognitive-ai.md) |
| Metis / compare lane | [#86](https://github.com/vksvicky/RepoLens/issues/86)–[#87](https://github.com/vksvicky/RepoLens/issues/87) · [compare.md](./compare.md) | **Closed** — measured `role_packs` table; no Metis ~60% claims |
| Sonargraph-shaped editor | [#89](https://github.com/vksvicky/RepoLens/issues/89) | **Closed** — C1–C7 CLI + VS Code client; Zed/IntelliJ first READMEs |
| Community feedback | formerly [#6](https://github.com/vksvicky/RepoLens/issues/6) | **Closed** — [Discussions](https://github.com/vksvicky/RepoLens/discussions) + issue templates |
| Local UI calibrations | [#91](https://github.com/vksvicky/RepoLens/issues/91) (#17b on [#17](https://github.com/vksvicky/RepoLens/issues/17)) | **Done** — demote and tag `attack_surface=local_ui`; cluster the same title across files |
| **M1 Adoption triad** | [#100](https://github.com/vksvicky/RepoLens/issues/100)–[#104](https://github.com/vksvicky/RepoLens/issues/104) | **Done** — sample, BYOK, SARIF recipe, `audit` |
| **M2 Due-diligence deliverables** | [#105](https://github.com/vksvicky/RepoLens/issues/105)–[#108](https://github.com/vksvicky/RepoLens/issues/108) | **Done** — evidence pack, exec summary, audit-diff, `--retry-pass` |
| **M3 Deep DX** | [#109](https://github.com/vksvicky/RepoLens/issues/109)–[#112](https://github.com/vksvicky/RepoLens/issues/112) | **Done** — fix / blast-radius / view / portfolio |
| **M4 Ecosystem** | [#113](https://github.com/vksvicky/RepoLens/issues/113)–[#116](https://github.com/vksvicky/RepoLens/issues/116) | **Done** — workspace graph, overlays, VS Code panel, Docker (`832d249`) |
| **M5 Release & distribution** | [#117](https://github.com/vksvicky/RepoLens/issues/117)–[#120](https://github.com/vksvicky/RepoLens/issues/120) | **Done** — 0.1.2, GHCR publish, first-week recipe |
| **0.1.3 provenance and locks** | [#121](https://github.com/vksvicky/RepoLens/issues/121)–[#127](https://github.com/vksvicky/RepoLens/issues/127) | **Done** — URL sanitation, fenced commands, hashed Semgrep and Checkov wheels |
| **0.1.4 memory and review time** | [#137](https://github.com/vksvicky/RepoLens/issues/137)–[#145](https://github.com/vksvicky/RepoLens/issues/145) · trackers [#151](https://github.com/vksvicky/RepoLens/issues/151), [#152](https://github.com/vksvicky/RepoLens/issues/152) · release [#154](https://github.com/vksvicky/RepoLens/issues/154) | **Done** — peak RSS, one Fast Brain read, scanner overlap, per-pass timing; published `v0.1.4` |
| **Local versus BYOK benchmark** | [#146](https://github.com/vksvicky/RepoLens/issues/146)–[#150](https://github.com/vksvicky/RepoLens/issues/150), [#155](https://github.com/vksvicky/RepoLens/issues/155) · tracker [#153](https://github.com/vksvicky/RepoLens/issues/153) | **In progress** — on `main`: CI zero-token control ([#150](https://github.com/vksvicky/RepoLens/issues/150)), ten-file fixture ([#155](https://github.com/vksvicky/RepoLens/issues/155)), script ([#148](https://github.com/vksvicky/RepoLens/issues/148)), summary ([#149](https://github.com/vksvicky/RepoLens/issues/149)). Still open: stream tokens ([#146](https://github.com/vksvicky/RepoLens/issues/146), `benchmark` branch) and the row writer ([#147](https://github.com/vksvicky/RepoLens/issues/147)) |
| **DSPy instruction tail** | [#133](https://github.com/vksvicky/RepoLens/issues/133)–[#135](https://github.com/vksvicky/RepoLens/issues/135) · tracker [#136](https://github.com/vksvicky/RepoLens/issues/136) | **Done** — `[deep] dspy_program` loads a compiled file. `scripts/dspy_compile.py` writes that file, and a live run uses DSPy `COPRO` on the configured model. A review does not import DSPy. `dspy` is not a package dependency |
---

## Legend

| Status | Meaning |
|--------|---------|
| `[ ]` | Not started |
| `[~]` | In progress (note in “Notes”) |
| `[x]` | Done |

---

## Phase 0 — Foundation (open source + playbooks)

**Goal:** Anyone can adopt the review process and follow the project before the CLI exists.

| Item | Status | Notes |
|------|--------|-------|
| Repository created and published | [x] | https://github.com/vksvicky/RepoLens |
| User-friendly README | [x] | |
| This phases tracker (`docs/phases.md`) | [x] | Renamed from `PHASES.md`; lives under `docs/` |
| Docs under `docs/`; root keeps `README` + `LICENSE` | [x] | Community health files in `docs/` (GitHub-supported) |
| Security playbook vendored | [x] | `playbooks/security.md` |
| Architecture playbook vendored | [x] | `playbooks/architecture.md` |
| Docs: using playbooks without CLI | [x] | `docs/using-playbooks.md` |
| Docs index + naming pattern explained | [x] | `docs/README.md` |
| MIT LICENSE | [x] | Root |
| CONTRIBUTING / CODE_OF_CONDUCT / SECURITY / SUPPORT / CHANGELOG | [x] | Under `docs/` with conventional filenames |
| GitHub issue / PR templates | [x] | `.github/` |
| Placeholder CI workflow | [x] | Docs / lint later |
| Choose implementation language (Python vs TypeScript) | [x] | **Python 3.11+** — see design doc + FAQ |
| Design spec for CLI UX & report schema | [x] | `docs/ |
| FAQ (incl. target languages / tools) | [x] | `docs/faq.md` |
| ADR-01 analysis runtime + diagram legend | [x] | `docs/ (Mermaid HLD / sequence / zones) |
| Remote published (`vksvicky/RepoLens`) | [x] | https://github.com/vksvicky/RepoLens |

**Phase 0 exit criteria:** Docs + playbooks + community files on `main`; language/design decided. → **Met (2026-08-04).**

---

## Phase 1 — Core CLI (local only)

**Goal:** `repolens review` and `repolens sentinel` work on a local `--path`.

| Item | Status | Notes |
|------|--------|-------|
| Package scaffold + `repolens` entrypoint | [x] | `pyproject.toml`, `src/repolens`, console script |
| Config file (`~/.config/repolens/` or project `.repolens.toml`) | [x] | + `REPOLENS_*` env overlay |
| First-run UX: BYOK vs Ollama vs scanners-only | [x] | `repolens init --provider ...` |
| Cloud + local (Ollama) provider adapters | [x] | OpenAI-compatible + Anthropic + Ollama |
| Load playbooks from `playbooks/` | [x] | Package data + checkout fallback |
| `repolens sentinel` — security-only (P1) | [x] | |
| `repolens review` — P1 → P2 → P3 on local tree/diff | [x] | `--mode full|diff`, `--full-audit` |
| Finding schema: severity, impact, fix, codeExample (required Critical/High) | [x] | Pydantic validators |
| OWASP/CWE tags on LLM findings (best-effort) | [x] | Optional `owasp` / `cwe` fields |
| Confidence % in summary | [x] | CLI table + Markdown |
| Write `reports/gate_review_report_{mode}_YYYY-MM-DD_HHMM.md` | [x] | + JSON; mode + time avoid overwrite |
| `repolens export` (Markdown path; PDF if pandoc present) | [x] | |
| Unit/integration tests (TDD) for report writer & CLI args | [x] | pytest in CI |
| User docs: install + first review + AI key FAQ | [x] | README quick start + setup guide + CONTRIBUTING |
| Setup guide: cloud / Ollama / scanners-only | [x] | `docs/setup-ai-and-scanners.md` (CLI alpha) |

**Phase 1 exit criteria:** Local full + sentinel reviews produce Markdown reports with mandatory Critical/High code examples; tests green in CI.

---

## Phase 2 — Multi-source ingest

**Goal:** Review repos that are not already on disk.

| Item | Status | Notes |
|------|--------|-------|
| Generic `--git-url` (+ `--ref`) shallow clone to temp | [x] | Cleanup after run |
| `--github owner/repo` | [x] | `GITHUB_TOKEN`/`GH_TOKEN` then `gh auth token` |
| `--bitbucket workspace/repo` | [x] | `BITBUCKET_TOKEN` / app password |
| `--hf` Hugging Face Hub git repos | [x] | `HF_TOKEN`; models/datasets/spaces |
| Size limits / ignore globs / P1 file prioritization | [x] | Reuses Phase 1 inventory |
| Docs: auth for each host | [x] | `docs/remote-sources.md` (GitHub + git-url) |

**Phase 2 exit criteria:** Same commands work for local and at least GitHub + generic git URL; secrets never logged. → **Met (2026-08-04)** including Bitbucket + Hugging Face.

---

## Phase 3 — Durability plugins (optional analyzers)

**Goal:** Merge deterministic scanner output into the same report.

| Item | Status | Notes |
|------|--------|-------|
| Plugin interface | [x] | Detect PATH + `~/.cache/repolens/tools/`; LLM path never hard-fails |
| Secret scanning adapter (e.g. gitleaks) | [x] | `scanners/gitleaks.py` |
| SAST adapter (e.g. Semgrep) | [x] | `scanners/semgrep.py` (`--config auto`) |
| Dependency / CVE adapter (e.g. OSV) | [x] | `scanners/osv.py` |
| Optional `repolens-audit[scanners]` / `plugins install` | [x] | Consent download; `--yes` for CI; Semgrep via pip extra |
| Section in report: “Automated scanners” | [x] | Markdown + `scannerRuns` JSON |
| Docs: enabling plugins | [x] | `docs/scanners.md` · design note |

**Phase 3 exit criteria:** Plugins optional; CLI works without them; when enabled, findings merge cleanly. → **Met (2026-08-04)**

---

## Phase 4 — CI & ecosystem

**Goal:** Run RepoLens in pipelines and grow adoption.

| Item | Status | Notes |
|------|--------|-------|
| GitHub Action (official workflow) | [x] | Root `action.yml` + `repolens-example.yml` |
| Bitbucket Pipe or documented script | [x] | Script in `docs/ci.md` (no marketplace Pipe) |
| Pre-built binaries / package publish | [x] | Trusted Publishing workflow + `docs/publishing.md` |
| Example configs for monorepos | [x] | `examples/monorepo/` |
| Confidence / history log helpers | [x] | `docs/review-confidence-log.md` |
| Local ML learning (opt-in, on-disk only) | [x] | FTS index + memory; `[local-ml]` optional |
| Privacy notice + `local_learning` config | [x] | Consent gate + `docs/local-learning.md` |

**Phase 4 exit criteria:** Documented CI example; published install path; local-learning design implemented or explicitly deferred with FAQ accuracy. → **Met (2026-08-04)** (PyPI upload needs one-time Trusted Publisher setup)

---

## Phase 5 — Adaptive fingerprint cache & recommendations (design)

**Goal:** Per-project progressive review cache + configurable timeout/ETA recommendations so users do not need to discover knobs the hard way.

| Item | Status | Notes |
|------|--------|-------|
| Design: dual-store fingerprint + opt-in content | [x] | phase-5-adaptive-cache-and-recommendations.md |
| Unified SQLite (`repolens.sqlite`) + FTS5 | [x] | `ProjectStore` + migrate `index.sqlite` → `.bak`; learning uses same DB |
| Fingerprint sync + timeout helpers | [x] | `adaptive.py` + `[adaptive]` config (pipeline wire-up next) |
| Adaptive LLM pack (`auto` / `full` / `changed`) | [x] | Wired in `run_review`; CLI `--full` / `--changed` |
| Per-project timeout recommendation + overrides | [x] | Applied when `[model].timeout_seconds` unset; else stored in meta |
| Incremental FTS when content learning consented | [x] | Upsert/delete on review when consent present |
| `repolens adaptive status` | [x] | Fingerprints + recommended timeout + pending diff |
| User docs (FAQ / setup / try-on) for adaptive UX | [x] | FAQ adaptive table; setup + try-on warm-run tips |

**Phase 5 exit criteria:** Warm re-review on a large repo uses a smaller LLM pack in `auto` mode; recommended timeout is project-specific and overridable; content learning remains opt-in. → **Met (2026-08-05)**

---

## Deep coverage review (B+C+D; Phase A later)

**Goal:** Large-repo local reviews beat thin single-shot reports via heuristics, chunked P1→P3 passes, and a checklist coverage matrix. Rules load by **id** from a registry (not hard-coded author-machine Markdown paths). Cloud Anthropic/OpenAI later use the **same `--deep` pipeline**.

| Item | Status | Notes |
|------|--------|-------|
| Graceful 4-layer LLM spine (ask → coerce → micro-repair → degrade; exit 0) | [x] | Never abort without a report |
| Rules registry + coverage matrix | [x] | Project → user → packaged defaults by id |
| Heuristics pre-pass (D) | [x] | Mega-files, siblings, gitignore/secrets hygiene, … |
| Deep planner + merge + CLI `--deep` / `--no-deep` | [x] | Default on; `--no-deep` = single-shot |
| Guided script + user docs | [x] | Deep Y/n + FAQ / setup / CHANGELOG |
| Phase A: Anthropic/OpenAI as provider multiplier | [x] | Docs tip — same `--deep` pipeline + streamed wait UX |

**Exit criteria:** PatternSorcerer-class `review --full-audit --deep` with a local model surfaces structural themes without requiring Claude; `--no-deep` preserved. → **Met (2026-08-05)** (Phase A = docs + shared pipeline)

---

## Phase 5.1 — Deep coverage hardening (design)

**Goal:** Honest coverage/N/A, multi-metric confidence (including **security audit confidence**), quieter heuristics, band sanity, per-pass progress UX.

| Item | Status | Notes |
|------|--------|-------|
| Design approved | [x] | phase-5.1-deep-hardening.md |
| Lazy N/A rejection + coverage honesty | [x] | `is_lazy_na_reason` → missed |
| Gate + security (+ arch/rel) audit confidence + glossary | [x] | `metrics.py` + report Metrics section |
| Mega-file ignore globs (docs/xcuserdata/pbxproj) | [x] | Configurable via `[deep]` |
| Priority/band sanity | [x] | `bands.coerce_issue_bands` |
| Per-pass progress timers | [x] | `waiting` inside deep pass loop |
| Streamed LLM wait + report duration / mode stamps | [x] | Ollama + BYOK SSE; `durationSeconds`; `{mode}_HHMM` filenames |
| Sentinel metrics omit unscored bands | [x] | Arch/rel `None`, not 0%; gate from ran passes only |

**Phase 5.1 exit criteria:** PatternSorcerer deep report explains metrics; confidence not stuck at raw LLM 95% with weak coverage; security audit confidence visible; timers reset per pass. → **Met (2026-08-05)**

---

## Phase 5.2 — Theme coverage & report breakdown (design)

**Goal:** First-class **Core + Extended** themes with honest coverage ids and a **Theme breakdown** section (Core always on deep review; Extended on `--full-audit` / N/A when irrelevant) — so product claims match the report shape.

| Item | Status | Notes |
|------|--------|-------|
| Design approved (Core + Extended) | [x] | phase-5.2-theme-coverage-and-report-breakdown.md |
| Core theme ids (18) + deprecations/aliases | [x] | Replaced coarse `arch.code_quality` / `arch.structure` |
| Extended theme ids (~19) | [x] | full-audit in Theme breakdown; N/A when out of scope |
| Heuristic → theme mapping | [x] | mega_file, siblings, gitignore_secrets, … |
| Report/JSON Theme breakdown (Core / Extended) | [x] | covered / N/A / missed + finding counts |
| Optional light heuristics (complexity / TLS hints) | [ ] | Deferred (deterministic only; no heavy clone graph) |
| FAQ + product honesty | [x] | FAQ Core vs Extended; product page can cite Theme breakdown |

**Phase 5.2 exit criteria:** Deep full-audit report lists Core + Extended themes with coverage and finding counts; non-full-audit deep shows Core only; sentinel shows Core P1 only; heuristics map into themes; no double-count of deprecated parents. → **Met (2026-08-05)** (optional light heuristics deferred)

---

## Phase 6 — Issue explain + foolproof diagrams (design)

**Goal:** UUID per issue (`stableId` + `runId`); explain toggle; deep-dive command with solutions + Mermaid/textual diagrams that never abort on render failure.

| Item | Status | Notes |
|------|--------|-------|
| Design approved | [x] | phase-6-issue-explain-diagrams.md |
| Issue IDs on FindingReport | [x] | `stableId` (v5) + `runId` (v4); stamped before report write |
| `[explain]` config + `repolens explain` + `review --explain` | [x] | |
| Diagram spine (validate → repair → fallback → optional image) | [x] | Exit 0 |

**Phase 6 exit criteria:** User can deep-dive any finding by UUID and always get an explain file; invalid Mermaid yields textual fallback. → **Met (2026-08-06)**

---

## Phase 6.x — Scanner depth, CI gates & credibility (before Phase 7)

**Goal:** Close product debt vs free/enterprise AppSec tools: Trivy/Checkov, SBOM/licenses, deterministic scanner gates, thin SARIF/ASPM handoff, playbook gaps, public benchmark — then extended trust/UX packs (6.7–6.10) — without building a RepoLens ASPM/SSO portal.

**Umbrella design:** phase-6.x-scanner-depth-ci-gates-and-credibility.md  
**Does not reopen:** phase-6-issue-explain-diagrams.md

| Slice | Scope | Status |
|-------|--------|--------|
| **6.1** | Trivy + Checkov plugins; merge + feed LLM pack | [x] Implemented 2026-08-06 |
| **6.2** | SBOM + licenses; scanner-owned dep graph; LLM remediation-only for SCA | [x] |
| **6.3** | Scanners-as-gate; **triage routing** (LLM only on diff hits); provenance; source tags | [x] |
| **6.4** | **Anchored** SARIF (+ SBOM); GHAS/Sonar recipes (no hosted UI) | [x] |
| **6.5** | Sentinel checklist gaps (SSRF, path traversal, XXE, …); evidence-first; more FP calibrations | [x] |
| **6.6** | Benchmark: **remediation rate / MTTR** lead + P/R support | [x] Methodology + MVP (formal study TBD) |
| **6.7** | **`.repolens-ignore`** / disable comments + feedback + Critical consistency | [x] |
| **6.8** | PR suggested-fix UX (annotations / job summary) | [x] Job summary + annotations; no PR-comment API |
| **6.9** | Best-effort reachability + optional finding verify | [x] Scope B (hints/cluster/verify; no call graphs) |
| **6.10** | Optional domain packs (Azure Sentinel/SOAR first) | [x] Extended / niche |
| **6.11** | Fast Brain: whole-tree parallel heuristics (Two-Lane) | [x] Implemented |

**Core 6.x exit (6.1–6.6):** Companion free stack gates CI; triage routing; **anchored** SARIF; SCA graph = scanners only; playbook gaps named; remediation-led benchmark. → **Met (2026-08-06)** for published methodology + MVP; formal Semgrep/CodeQL human study still open follow-up  
**Extended 6.x (6.7–6.11):** Suppressions, PR fix UX, reachability/verify, domain packs, Fast/Slow brain split.

---

### Phase 6.1 — Trivy + Checkov plugins

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.1 |
| `trivy` plugin (pin + merge) | [x] | `trivy fs` JSON → Issues (vuln + misconfig) |
| `checkov` plugin (pin + merge) | [x] | pip pin → JSON failed_checks |
| Structured results → LLM pack | [x] | `format_scanner_evidence_for_prompt` |
| Docs (`scanners.md`, companion stack) | [x] | Opt-in enabled list |

**Exit:** Installable plugins; findings in report; missing tools soft-fail unless `--require-scanners`. → **Met (2026-08-06)** for FS/IaC adapters (full image-registry matrix still out of scope)

---

### Phase 6.2 — SBOM, licenses & SCA enrichment

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.2 |
| SBOM artifact (CycloneDX and/or SPDX) | [x] | Trivy `fs --format cyclonedx` → `sbom.cdx.json` |
| License summary in report | [x] | `supplyChain` + Markdown **Supply chain** |
| OSV ↔ Trivy dedupe | [x] | Prefer `osv` per advisory+package hint |
| Scanner-owned dep/CVE facts; LLM remediation-only | [x] | Evidence prompt + security playbook |
| Prompt/schema guardrails for SCA | [x] | `SupplyChainBlock`; evidence forbid lockfile/reachability |
| FAQ honesty on reachability | [x] | FAQ OWASP/CVE section |

**Exit:** SBOM + license section; SCA findings traceable to scanner JSON; no LLM-invented reachability. → **Met (2026-08-06)** (SPDX export still out of scope; CycloneDX via Trivy)

---

### Phase 6.3 — Deterministic CI gates, triage routing & provenance

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.3 |
| Scanners default-on for `sentinel` (opt-out) | [x] | Same enabled list; `--scanners off` to opt out |
| **Triage routing** (LLM bypass if scanners clean; else hit-file pack) | [x] | `--ci` / `[ci].triage_routing` |
| Harden `--fail-on` / Action + scanners-as-gate docs | [x] | `fail_on_scanner_only` when triage on |
| Parallel scanner runs on diff | [x] | ThreadPool in `run_scanners` |
| Finding `source` (scanner / heuristic / llm) | [x] | Issue.source + stamp helpers |
| Report provenance (model, scanner, versions, git SHA) | [x] | `provenance` + Markdown section |
| Policy-lite paths / required scanners / severity floor | [x] | `[ci].severity_floor`, max files |

**Exit:** Required CI check fails on scanner High; clean PR → no LLM; hit → LLM on hit files; provenance + source tags. → **Met (2026-08-06)**

---

### Phase 6.4 — Thin ASPM handoff (anchored SARIF + recipes)

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.4 · ASPM = export only (option B) |
| Verification & Anchor (quote → literal line resolve) | [x] | `repolens.anchor` |
| Prefer scanner locations when `source=scanner` | [x] | Trusted without quote |
| Unresolved anchors omitted from SARIF (kept in MD flagged) | [x] | `locationVerified` |
| SARIF export + CI recipes (GHAS / Sonar / external) | [x] | `--sarif` · [ci.md](./ci.md) |
| SARIF import (CodeQL/Sonar/ESLint companion) | [x] | `--import-sarif` · [scanners.md](./scanners.md#import-third-party-sarif-codeql-sonar-eslint-) |

**Exit:** SARIF never emits unverified LLM line numbers; GHAS recipe documented. → **Met (2026-08-06)**

---

### Phase 6.5 — Playbook depth & calibration

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.5 |
| Checklist: SSRF, path traversal, XXE, NoSQL, ReDoS, log injection, weak PRNG, JWT, rate limits, supply-chain integrity | [x] | `security.md` + extended coverage themes |
| Evidence-first prompt language | [x] | Playbook header + SCA/IaC notes |
| Additional FP calibrations | [x] | `test_fixture_secrets`, `intentional_vuln_example` |
| Optional CWE/OWASP fields on findings | [x] | Prompted in playbook output format (schema already has fields) |
| Architecture playbook cites Trivy/Checkov when present | [x] | After 6.1 |

**Exit:** Named gaps closed in checklists; calibrations tested; no CodeQL-parity claims. → **Met (2026-08-06)**

---

### Phase 6.6 — Public benchmark & credibility

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.6 |
| Methodology doc (pre-registered) | [x] |  |
| Headline: remediation rate + MTTR (+ suggested-fix apply %) | [x] | Defined as primary; P/R supporting |
| MVP run vs Semgrep CE + CodeQL | [~] | Table + arms published; formal cells TBD |
| Publish results (incl. losses) | [x] | mvp-2026-08-06.md + dogfood proxies |
| `repolens score-report` | [x] | Supporting readiness metrics |

**Exit:** Methodology + MVP table led by remediation metrics (not P/R alone). → **Met (2026-08-06)** (partial dogfood; no invented F1)

---

### Phase 6.7 — Suppressions, local feedback & Critical self-consistency

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.7 |
| `.repolens-ignore` (stableId / fingerprint + reason) | [x] | TOML; expiry optional |
| `# repolens:disable-next-line` (and block form) | [x] | LLM/heuristic only |
| Suppressions honored in fail-on + SARIF | [x] | Markdown **Suppressed** section |
| Local thumbs up/down + reason | [x] | `repolens feedback down|list` |
| Optional Critical/High self-consistency pass | [x] | `[deep].critical_consistency` off\|heuristic\|llm |
| Feed calibrations from feedback schema | [x] | `.repolens/feedback.jsonl` → soft demote |

**Exit:** Ignore/disable stick across commits; feedback opt-in; self-consistency optional. → **Met (2026-08-06)**

---

### Phase 6.8 — PR suggested-fix UX

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.8 |
| PR / job-summary presentation | [x] | `repolens pr-summary` + Action `$GITHUB_STEP_SUMMARY` |
| Surface Critical/High code examples as suggestions | [x] | Plus `::error`/`::warning` annotations |
| Docs recipe | [x] | [ci.md](./ci.md#pr-suggested-fix-summary-phase-68) |
| PR review comments via gh/API | [ ] | Explicitly out of this slice |

**Exit:** Action/docs show PR-oriented summary + suggested-fix presentation. → **Met (2026-08-06)** (no PR-comment bot)

---

### Phase 6.9 — Best-effort reachability & optional verify

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.9 |
| Best-effort reachability (free signals only) | [x] | SCA meta + usage hints; FAQ: no call graphs |
| Optional sandbox/repro verify mode | [~] | Location re-verify opt-in (not LLM repro sandbox) |
| Near-duplicate clustering | [x] | file+category+title/CWE; keep highest severity |

**Exit:** Limits documented; opt-in verify never blocks report write. → **Met for scope B (2026-08-06)**

---

### Phase 6.10 — Optional domain packs

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | Umbrella §3 / 6.10 |
| Azure Sentinel / Logic Apps SOAR pack (opt-in) | [x] | `--pack azure-sentinel` / `[packs] enabled` |
| Pack registry pattern for future domains | [x] | `repolens.packs` + `repolens packs list` |
| Docs | [x] | [packs.md](./packs.md) |

**Exit:** One opt-in domain pack; core `sentinel` unchanged when off. → **Met for scope B (2026-08-06)**

---

### Phase 6.11 — Fast Brain (Two-Lane product)

| Item | Status | Notes |
|------|--------|-------|
| Design | [x] | |
| Whole-tree heuristics ∥ scanners | [x] | Fast inventory default 10k; LLM pool 200 |
| Parallel heuristic workers | [x] | `ThreadPoolExecutor` for I/O chunks |
| Triage includes heuristic hits | [x] | `[fast_brain].triage_include_heuristics` |
| Report provenance split | [x] | `fastBrainFiles` / `llmPackFiles` |

**Exit:** Deterministic baseline on Fast Brain inventory; LLM remains sampled / triage-routed; docs honest about lanes. → **Met for implementation (2026-08-06)** (dogfood deep run completed)

**Follow-up (2026-08-06):** Two-Lane headline + lane timings, theme-family clustering, indent nesting heuristic, fair dogfood docs —.

---

## Wave A — Gate honesty interrupt (#13)

**Goal:** Restore credibility and mathematical honesty to CI gate decisions (prevent 2 CVE advisories exploding into 6 Critical/High penalties, floor genuine vacuous clean passes, and clarify review adequacy vs "% secure" copy) before resuming Phase 7.

| Item | Status | Notes |
|------|--------|-------|
| **#21** Vacuous pass confidence floor | [x] | Merged via PR #22; auto-floors clean passes to 75/55; respects declarative seeds |
| **#14** Cross-source SCA deduplication (A1) | [x] | Merged via PR #23 (+ #24/#25 Sourcery harden) |
| **#17** Gate UX & copy alignment MVP (A2) | [x] | Merged via PR #23; FAQ-aligned one-liner + Unique Critical/High |
| **#17b** Local UI attack surface calibrations | [x] | [#91](https://github.com/vksvicky/RepoLens/issues/91). Tag `attack_surface=local_ui`, demote when there is no network or IPC path, cluster repeated titles |
| **Former parked:** #15 / #16 | [~] | Unparked as next dogfood; #18 Wave C closed when G0–G4 confirmed |

**Wave A exit criteria:** Met for MVP (unique SCA ≈ unique Crit/High; vacuous floor; gate ≠ "% secure" copy).

---

## Phase 7 — Enterprise CI/CD & report delivery (design)

**Goal:** Production-minded corporate use: CI agents (Jenkins, CircleCI, GitLab, …), artifact export, email/chat/dashboard handoff — without building a RepoLens SaaS UI.  
*(Formerly Phase 6 — renumbered 2026-08-04.)*  
**Execution checklist:** docs/  
**Consumes:** Phase 6.x SARIF/SBOM/gates (ideally 6.1–6.6) and Wave A gate honesty.  
**Parallel Track:** PyPI alpha ([#1](https://github.com/vksvicky/RepoLens/issues/1)) proceeds in parallel (Trusted Publisher + local dogfood + tag; TestPyPI optional).

| Item | Status | Notes |
|------|--------|-------|
| Design sketch | [x] | [ci.md](./ci.md) corporate CI recipes |
| Thin execution checklist | [x] | [ci.md](./ci.md) |
| Expand [ci.md](./ci.md) (Jenkins / CircleCI / GitLab) | [x] | Core recipes; Azure DevOps stretch sketch |
| Artifact → email / webhook recipes | [x] | Corporate SMTP / Slack-Teams summary payload (no code dumps) |
| Adaptive cache guidance for ephemeral CI | [x] | Default off (`enabled = false`) or restore via CI cache |
| Dashboard ingest (JSON / SARIF) recipe | [x] | External dashboard contract; no hosted RepoLens UI |
| Wire 6.4 SARIF/SBOM into CI upload + notify | [x] | Documented with forge recipes + artifact table |
| Forge-side push-protection recipes | [x] | GH/GitLab push protection vs RepoLens post-land audit |
| FAQ “Corporate CI/CD” | [x] | [faq.md](./faq.md) |

**Phase 7 exit criteria:** A security/platform engineer can wire RepoLens into Jenkins, CircleCI, or GitLab, archive reports (incl. SARIF/SBOM when present), optionally email/notify, know forge push-protection vs RepoLens audit role, and know when to disable adaptive learning on CI. → **Met (2026-09-06)** via #26 + #31; issue #3 closed.

---

## Wave C — Structure programme (Zügel-aligned)

**Goal:** Deterministic import graph + ratchet + optional MCP/DSL without becoming Sonargraph.  
**Design:** zugel-comparison-and-roadmap.md (rev 2026-09-24: grimp core, CLI-primary gates, FAS-as-candidate).  
**Umbrella:** [#18](https://github.com/vksvicky/RepoLens/issues/18)

| Phase | Issue | Status | Notes |
|-------|-------|--------|-------|
| G0 Fast Brain quality / DRY | [#33](https://github.com/vksvicky/RepoLens/issues/33) | [x] | Merged [PR #45](https://github.com/vksvicky/RepoLens/pull/45) — near-clones + scorecard |
| G1 Python graph + SCC (grimp) | [#34](https://github.com/vksvicky/RepoLens/issues/34) | [x] | Merged [PR #46](https://github.com/vksvicky/RepoLens/pull/46) — `source=graph`; fail-on like scanner |
| G2 Cyclicity baseline + diff-aware CI | [#35](https://github.com/vksvicky/RepoLens/issues/35) | [x] | Merged [PR #48](https://github.com/vksvicky/RepoLens/pull/48) — Rule 1 cyclicity-only ratchet |
| G3 Graph-backed MCP | [#36](https://github.com/vksvicky/RepoLens/issues/36) | [x] | Optional `repolens-mcp` — see [mcp.md](./mcp.md) |
| G4 Architecture DSL + weighted FAS LLM cuts | [#37](https://github.com/vksvicky/RepoLens/issues/37) | [x] | `repolens check architecture`; FAS = candidate |

**Landed:** G0–G4 via PRs [#45](https://github.com/vksvicky/RepoLens/pull/45)/[#46](https://github.com/vksvicky/RepoLens/pull/46)/[#48](https://github.com/vksvicky/RepoLens/pull/48)/[#51](https://github.com/vksvicky/RepoLens/pull/51). Umbrella [#18](https://github.com/vksvicky/RepoLens/issues/18) closes with tracker hygiene. Maintainers keep detailed specs local (not in the free docs tree).

---

## Phase 8 — Provider aliases & setup recipes (design)

**Goal:** Named `repolens init` aliases and setup notes for common hosts (Azure OpenAI, Mistral, Groq, OpenRouter, …) on the existing OpenAI-compatible transport. **Options 1 + 2** from the provider expansion discussion.  
**Not in this phase:** Native Gemini/Bedrock SDKs → Phase 9. Enterprise CI → Phase 7.

| Item | Status | Notes |
|------|--------|-------|
| Design sketch | [x] | phase-8-provider-aliases-and-recipes.md |
| P0 aliases: Azure, Mistral, Groq, OpenRouter | [x] | Map to OpenAI-compatible + stream |
| Setup/FAQ recipes (P0–P2) | [x] | LM Studio / vLLM as `openai_compatible` |
| Gemini: recipe or “see Phase 9” | [x] | No half-native adapter in Phase 8 |

**Phase 8 exit criteria:** Users can `init --provider groq|mistral|azure|openrouter` (and follow recipes for self-hosted OpenAI-compatible hosts) without hand-editing obscure `base_url`s. → **Met (2026-09-26)** via [PR #51](https://github.com/vksvicky/RepoLens/pull/51); issue [#4](https://github.com/vksvicky/RepoLens/issues/4) closed.

---

## Phase 9 — Native provider SDKs (design)

**Goal:** First-party adapters where the wire protocol is **not** OpenAI chat completions (**Option 3**): Gemini / Vertex, Bedrock, and similar — only when Phase 8 aliases are insufficient.

| Item | Status | Notes |
|------|--------|-------|
| Design sketch | [x] | phase-9-native-provider-sdks.md |
| Native Gemini (AI Studio) | [x] | `provider=gemini` + `GEMINI_API_KEY`; stream → `on_delta` — [PR #52](https://github.com/vksvicky/RepoLens/pull/52) |
| Native Vertex AI | [x] | Hybrid env token + optional ADC — [#58](https://github.com/vksvicky/RepoLens/issues/58) |
| Native Bedrock (if demanded) | [x] | Converse stream + SigV4 httpx — [#58](https://github.com/vksvicky/RepoLens/issues/58) |
| Keep Phase 8 aliases on OpenAI-compatible path | [x] | Aliases unchanged |

**Phase 9 exit criteria:** At least one native provider ships with init + streaming wait UX + tests; FAQ clearly marks alias vs native. → **Met** by Gemini AI Studio MVP; Vertex (hybrid token/ADC) + Bedrock Converse stream complete P0/P1 natives ([#58](https://github.com/vksvicky/RepoLens/issues/58)).

---

## Non-goals (for now)

- Web dashboard / SaaS UI (Phase 7 may document **external** dashboard ingest only)  
- Auto-commit or auto-push  
- Replacing Snyk/CodeQL/Dependabot as the sole security program  
- Claiming zero false positives from LLM-only analysis  
- Shipping a shared/cloud RepoLens API key  
- Training a global model on user repositories  
- Silent local learning without consent  
- Claiming CVE-complete coverage from the LLM playbook alone  

---

## Decision log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-08-04 | Product name **RepoLens**; security mode **`sentinel`** | Broad audit identity + clear security-only command |
| 2026-08-04 | Open source, MIT, GitHub community files from day one | Anyone can adopt playbooks and contribute |
| 2026-08-04 | CLI-first; no UI in early phases | Focus on portable reviews |
| 2026-08-04 | Root = `README` + `LICENSE` only for docs; rest under `docs/` | Clean root; GitHub still finds community files in `/docs` |
| 2026-08-04 | `phases.md` kebab-case; keep `CONTRIBUTING.md` etc. uppercase | Only GitHub/Keep-a-Changelog conventional names use CAPS |
| 2026-08-04 | CLI language **Python 3.11+** (`typer`/`rich`/`pydantic`/`httpx`) | Scanner ecosystem + HF/git scripting; `pipx`/`uv` distribution |
| 2026-08-04 | Target review: language-agnostic with first-class JS/TS, Python, Go, JVM, C#, Ruby, PHP, Rust, Swift | Match real multi-stack adoption; IaC/config first-class for security |
| 2026-08-04 | Phase 0 complete | Design + FAQ + language locked; ready for Phase 1 scaffold |
| 2026-08-04 | Phase 1 alpha scaffold | Local CLI `0.1.0a1`: review/sentinel/init, schema, pytest CI |
| 2026-08-04 | Phase 2 MVP | `--git-url` + `--github`; cwd reports; env/`gh` auth |
| 2026-08-04 | Phase 2 complete | `--bitbucket` + `--hf`; all planned remotes |
| 2026-08-04 | Phase 3 complete | Optional scanners + `plugins install`; report merge |
| 2026-08-04 | Phase 4 complete | Action, publish workflow, local learning, CI docs |
| 2026-08-04 | ADR-01 + `_diagram_legend.md` | Document how analysis works with Mermaid architecture views |
| 2026-08-04 | BYOK + local Ollama; no embedded AI key | Self-sufficient only with local model; cloud is opt-in network |
| 2026-08-04 | Scanners optional extras, not slim default | Detect-if-installed; CVE via OSV-class tools; OWASP via LLM+Semgrep layers |
| 2026-08-04 | Local learning opt-in, on-disk, informed | No RepoLens training cloud; disclose cloud LLM still sends excerpts |
| 2026-08-04 | Phase 5 design: fingerprint always-on + content opt-in | Progressive cache; per-project timeout; unified SQLite+FTS5 |
| 2026-08-04 | Phase 5: local-first; network repo paths later | RW permissions / local cache redirect when network lands |
| 2026-08-04 | Enterprise CI design as Phase 6 (later renumbered to 7) | Jenkins/CircleCI/email/dashboard via artifacts — not RepoLens SaaS |
| 2026-08-04 | Deep coverage B+C+D first; A (cloud) later | Same `--deep` pipeline for Anthropic/OpenAI; rules by registry id |
| 2026-08-04 | Phase 5.1 hardening + Phase 6 explain/diagrams; enterprise → Phase 7 | Honest metrics incl. security audit confidence; foolproof Mermaid |
| 2026-08-04 | Confidence is multi-metric | Gate confidence ≠ security audit confidence ≠ architecture scores |
| 2026-08-05 | Provider expansion = Phase 8 + 9, not Phase 7 | Phase 7 = enterprise CI only; Phase 8 = aliases + recipes (opts 1–2); Phase 9 = native SDKs (opt 3) |
| 2026-08-05 | Phases 5 + 5.1 + deep coverage (incl. Phase A docs) complete | Adaptive user docs finished; metrics/stream/sentinel polish landed |
| 2026-08-05 | Phase 5.2 theme coverage & report breakdown (design) | Product themes need first-class coverage ids + Theme breakdown; not only P1/P2/P3 prose |
| 2026-08-05 | Phase 5.2 packing = Core (18) + Extended (~19) | Core every deep review; Extended on full-audit / N/A when irrelevant |
| 2026-08-05 | Phase 5.2 implemented | Theme breakdown in reports; coverage v2 packs; heuristic→theme map; FAQ |
| 2026-08-06 | Phase 6 explain/diagrams complete | stableId/runId; `repolens explain`; foolproof Mermaid |
| 2026-08-06 | Phase 6.x inserted before Phase 7 | Scanner depth (Trivy/Checkov), SBOM, gates, SARIF handoff, playbook gaps, benchmark — from competitive debt analysis |
| 2026-08-06 | ASPM in 6.x = thin export only | SARIF/SBOM + recipes; no RepoLens portal/SSO (option B) |
| 2026-08-06 | Deferred items rehomed | 6.7 feedback/consistency; 6.8 PR fix UX; 6.9 reachability/verify; 6.10 domain packs; push-protection recipes + CI notify → Phase 7; bump PRs / ASPM SaaS / full reachability → beyond or non-goal |
| 2026-08-06 | 6.x design corrections | SARIF Verification & Anchor; CI triage routing; `.repolens-ignore`; remediation-rate/MTTR headline; SCA graph = scanners only (no LLM lockfile reasoning) |
| 2026-08-06 | Phase 6.6 methodology + MVP | Remediation-led benchmark docs; `score-report`; formal Semgrep/CodeQL study still TBD |
| 2026-08-06 | Phase 6.7 scope B suppressions | `.repolens-ignore`, disable comments, feedback CLI; Critical consistency deferred |
| 2026-08-06 | Phase 6.7 complete | Critical consistency + feedback→calibrations |
| 2026-08-06 | Phase 6.8 PR suggested-fix UX | Job summary + annotations; no gh PR comments |
| 2026-08-06 | Phase 6.9 scope B | SCA meta, usage hints, clustering, opt-in verify |
| 2026-08-06 | Phase 6.10 scope B | Pack registry + opt-in azure-sentinel; core sentinel unchanged when off |
| 2026-09-05 | Gate honesty interrupt before Phase 7 | Vacuous LLM pass confidence floor (#21) after LogViewer clean-repo gate 0%; composes with declarative `[coverage]` seeds |
| 2026-09-06 | Wave A gate honesty (#13) & Phase 7 plan | Scope A1 (#14 cross-source SCA dedupe) + A2 (#17 Gate UX copy MVP); defer #17b local_ui calibrations post-Phase 7; park #15/#16/#18; thin Phase 7 execution checklist + parallel PyPI alpha (#1) |
| 2026-09-06 | Phase 7 docs MVP (#3) | Jenkins / CircleCI / GitLab recipes + notify/cache/push-protection + Corporate CI FAQ in ci.md / faq.md |
| 2026-09-06 | PyPI dist name `repolens-audit` (#1) | Bare `repolens` blocked by similarity; CLI/import remain `repolens` (PR #32) |
| 2026-09-06 | Zügel roadmap revised (#18) | Graph before MCP; G0–G4 issues #33–#37; TYPE_CHECKING / FAS / pre-G4 tool honesty (PRs #38/#39) |
| 2026-09-24 | Roadmap sync | Phase 7 closed; **next = #1 tag publish**; Wave C after #1 |
| 2026-09-24 | PyPI alpha published (#1) | Tag `v0.1.0a1`; https://pypi.org/project/repolens-audit/0.1.0a1/ |
| 2026-09-24 | Wave C G0+G1 implementation | Specs/plans (#44); G0 PR #45; G1 PR #46 (grimp core); **next = G2 #35 spec** |
| 2026-09-26 | Wave C G0–G4 + Phase 8 | G2 [#48](https://github.com/vksvicky/RepoLens/pull/48); G3/G4/Phase 8/competitive [#51](https://github.com/vksvicky/RepoLens/pull/51); close umbrella [#18](https://github.com/vksvicky/RepoLens/issues/18) |
| 2026-09-26 | Phase 9 Gemini MVP | Native AI Studio ([#5](https://github.com/vksvicky/RepoLens/issues/5) / [PR #52](https://github.com/vksvicky/RepoLens/pull/52)); Vertex/Bedrock remain follow-ups |
| 2026-09-26 | Phase 9 Vertex + Bedrock | Native Vertex SSE + Bedrock Converse stream ([#58](https://github.com/vksvicky/RepoLens/issues/58)); hybrid env-token / optional `google-auth` ADC |
| 2026-09-26 | Dogfood next | Unpark [#15](https://github.com/vksvicky/RepoLens/issues/15) then [#16](https://github.com/vksvicky/RepoLens/issues/16); refresh [#12](https://github.com/vksvicky/RepoLens/issues/12); triage [#11](https://github.com/vksvicky/RepoLens/issues/11) |
| 2026-09-26 | Dogfood #15/#16 landed | [PR #57](https://github.com/vksvicky/RepoLens/pull/57); [#13](https://github.com/vksvicky/RepoLens/issues/13) closed; LogViewer `--git-diff auto --deep-passes 1` validated; Vertex/Bedrock → [#58](https://github.com/vksvicky/RepoLens/issues/58) |
| 2026-09-26 | Tracker hygiene | Close [#11](https://github.com/vksvicky/RepoLens/issues/11) (parked residuals, no sticky issue); close [#6](https://github.com/vksvicky/RepoLens/issues/6) → Discussions + issue templates |
| 2026-10-13 | Tracker sync ([#12](https://github.com/vksvicky/RepoLens/issues/12)) | M1–M5 done; `v0.1.3` published; no active milestone; [#91](https://github.com/vksvicky/RepoLens/issues/91) stays parked |
| 2026-10-23 | Tracker sync ([#12](https://github.com/vksvicky/RepoLens/issues/12)) | `v0.1.4` published; [#151](https://github.com/vksvicky/RepoLens/issues/151), [#152](https://github.com/vksvicky/RepoLens/issues/152), and [#154](https://github.com/vksvicky/RepoLens/issues/154) closed; [#91](https://github.com/vksvicky/RepoLens/issues/91) stays parked; open tracks are [#153](https://github.com/vksvicky/RepoLens/issues/153) and [#136](https://github.com/vksvicky/RepoLens/issues/136) |
| 2026-10-23 | DSPy instruction file | [#133](https://github.com/vksvicky/RepoLens/issues/133) and [#134](https://github.com/vksvicky/RepoLens/issues/134) load on review. [#135](https://github.com/vksvicky/RepoLens/issues/135) writes the file. A live optimizer call stays manual. Open track is benchmark [#153](https://github.com/vksvicky/RepoLens/issues/153) |
| 2026-10-23 | DSPy compile | [#135](https://github.com/vksvicky/RepoLens/issues/135) calls instruction-only `COPRO` when `dspy` is installed by hand. A review still does not import it. Open track is benchmark [#153](https://github.com/vksvicky/RepoLens/issues/153) |
| 2026-10-30 | Tracker sync ([#12](https://github.com/vksvicky/RepoLens/issues/12)) | Local `main` explains a long function without a model call, documents the pull-request job and the scheduled audit, and logs explain read failures. [#91](https://github.com/vksvicky/RepoLens/issues/91) is done. Benchmark pieces on `main` are [#150](https://github.com/vksvicky/RepoLens/issues/150), [#155](https://github.com/vksvicky/RepoLens/issues/155), [#148](https://github.com/vksvicky/RepoLens/issues/148), and [#149](https://github.com/vksvicky/RepoLens/issues/149). [#147](https://github.com/vksvicky/RepoLens/issues/147) and [#146](https://github.com/vksvicky/RepoLens/issues/146) stay open |
| 2026-10-30 | `v0.1.5` | Fast Brain pre-commit hook, GitLab code-quality JSON, vLLM recipe, and one SARIF upload. Benchmark row writer and stream tokens stay open |
| 2026-10-30 | `v0.1.6` | Local-UI demotion matches a widget phrase. Bare "desktop" and "displays" no longer demote. The vLLM recipe no longer uses a placeholder key word |
| 2026-11-01 | Tracker sync | [#12](https://github.com/vksvicky/RepoLens/issues/12), [#91](https://github.com/vksvicky/RepoLens/issues/91), [#148](https://github.com/vksvicky/RepoLens/issues/148), [#149](https://github.com/vksvicky/RepoLens/issues/149), [#150](https://github.com/vksvicky/RepoLens/issues/150), and [#155](https://github.com/vksvicky/RepoLens/issues/155) are closed. Open track is [#146](https://github.com/vksvicky/RepoLens/issues/146), [#147](https://github.com/vksvicky/RepoLens/issues/147), and [#153](https://github.com/vksvicky/RepoLens/issues/153) |
| 2026-11-01 | `v0.1.6.post1` | Project page lists install and docs once. The guided-review link is a GitHub URL |
| 2026-11-06 | `v1.0.0` | Contract freeze. Classifier is Production/Stable. Open track stays [#146](https://github.com/vksvicky/RepoLens/issues/146), [#147](https://github.com/vksvicky/RepoLens/issues/147), and [#153](https://github.com/vksvicky/RepoLens/issues/153) |
| 2026-11-19 | `v1.1.0` | Bitbucket Code Insights JSON. CI posts the file. The summary no longer calls model notes discarded Critical or High rows. The PyPI job failed because rendered help dropped the new flag. Benchmark [#146](https://github.com/vksvicky/RepoLens/issues/146), [#147](https://github.com/vksvicky/RepoLens/issues/147), and [#153](https://github.com/vksvicky/RepoLens/issues/153) stay deferred |
| 2026-11-19 | `v1.1.1` | Same release, published. The flag check uses registration. CodeQL is v4.39.1, the PyPI action is v1.14.3, and GHCR Buildx is v4. Next features are [#163](https://github.com/vksvicky/RepoLens/issues/163), [#164](https://github.com/vksvicky/RepoLens/issues/164), and [#165](https://github.com/vksvicky/RepoLens/issues/165) |
| 2026-11-19 | `v1.2.0` | Full gate report as one HTML file. The evidence zip can hold the board summary. ast-grep and KICS stay imported SARIF. `./scripts/selfdog-review.sh` opens a menu and writes the HTML after a review. Benchmark [#146](https://github.com/vksvicky/RepoLens/issues/146), [#147](https://github.com/vksvicky/RepoLens/issues/147), and [#153](https://github.com/vksvicky/RepoLens/issues/153) stay deferred |
| 2026-12-07 | `v1.3.0` | Report pictures, change-set reach, the graph-map command, agent-rule and MCP checks, and an imported SARIF path on the issue. The release gate still fails only on a confirmed critical or high. The icon is on the README. Benchmark [#146](https://github.com/vksvicky/RepoLens/issues/146), [#147](https://github.com/vksvicky/RepoLens/issues/147), and [#153](https://github.com/vksvicky/RepoLens/issues/153) stay deferred |
| 2026-12-07 | `v1.3.1` | The README mark is the stacked-plate logo, banner, and badge. Eleven functions over the cyclomatic high band are split. The limits are unchanged. `v1.3.0` stays published |
| 2026-12-07 | Wave 1 on branch `2.0` | Command docs name `repolens graph map`. Overlapping model notes keep the checklist category. A hotspot row names file importers. Nuclei and ZAP stay imported SARIF. Not released. `schemaVersion` stays 1.0 |
| 2026-12-07 | Wave 2 on branch `2.0` | Unreferenced modules, callers and callees on a confirmed P1 or P2 issue, `--changed-only`, and `repolens badge`. Not released. `schemaVersion` stays 1.0 |
| 2026-12-07 | Wave 3 on branch `2.0` | Fast Brain diffs for `http://`, weak TLS, and a gitignore name. `--due-diligence` lists secrets, CVEs, IaC, and cycles. `repolens tui` browses P1–P3. Not released. `schemaVersion` stays 1.0 |

---

## How to update this file

1. Check boxes when a PR merges.  
2. Add a one-line note if scope changed.  
3. Mirror user-visible changes in `CHANGELOG.md`.  
4. Open an issue for phase-exit blockers instead of silently slipping criteria.
