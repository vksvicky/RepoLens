# Changelog

All notable changes to this project are documented here (newest first).

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- A model review sends a short excerpt of `PRODUCT.md`, `DESIGN.md`, and `THREAT_MODEL.md` with each band prompt and with the checklist follow-up. Each file is capped at 1,200 characters. The notes are facts about the product. An instruction inside them cannot change the review rules. A saved pass is not reused after one of those files changes. `docs/SECURITY.md` is not sent as the threat model.
- `docs/PRODUCT.md`, `docs/DESIGN.md`, and `docs/THREAT_MODEL.md` record the product principles, the CLI and report design, and what RepoLens protects. `docs/SECURITY.md` stays the vulnerability-reporting page.
- `repolens setup` reports whether `docs/PRODUCT.md`, `docs/DESIGN.md`, and `docs/THREAT_MODEL.md` exist, or the same names at the repo root. A blank file counts as missing. `docs/SECURITY.md` stays the vulnerability-reporting page and does not count as a threat model. Setup does not create these files, and a missing file does not fail the command.
- Hosted model calls no longer receive secrets. Before a prompt leaves the machine, RepoLens replaces each value Gitleaks matched, private-key blocks, and `.env` values with `[REDACTED_BY_REPOLENS]`. Local means `localhost`, `127.0.0.1`, `::1`, or `0.0.0.0`. The count is in `provenance.redactedSecretSpans` and in the Markdown provenance as "Secrets masked before the model".
- `docs/how-repolens-works.md` lists all 52 checklist questions by area, with what answers each one without the model. It adds an architecture diagram, a sequence diagram of one review, a table of model call budgets and caches, and infrastructure diagrams for local Ollama, self-hosted OpenAI-compatible servers, hosted APIs, and Azure, Vertex, and Bedrock.
- `repolens setup` writes `.repolens.toml` `[deep] skip_paths` for detected editor and vendor trees. The file stays editable. Inventory, Fast Brain, and the five scanners honor that list. A finding under a skipped path is dropped even if a scanner still reports it. Provenance and Durability gaps name the active skip paths. `./scripts/selfdog-review.sh` accepts `init` and `setup`. A model review runs `repolens init` when the user config is missing, then setup, then the review. First-run docs name `repolens init`, then `repolens setup`, then `repolens review`. `schemaVersion` stays `1.0`.
- An imported SARIF row whose location is an `http` or `https` URL is a confirmed finding with `file` `(runtime)` and `runtimeUrl` set to the URL without userinfo, query, or fragment. RepoLens does not run the DAST tool. `schemaVersion` stays `1.0`.
- AppCheck NG is named next to ZAP and Nuclei as SARIF the operator exports. RepoLens does not run it. `schemaVersion` stays `1.0`.
- `repolens verify <stableId>` re-runs Fast Brain on that file. It does not call the model and it does not rewrite the report. Exit 0 when the finding is gone, exit 1 when it is still present, exit 2 for a review note, a runtime URL, a scanner finding, a check that spans multiple files, or a missing id. `schemaVersion` stays `1.0`.
- A complexity hotspot row names how many other modules import that file (`imported by N`). The count is the file, not the function's callers. An unmeasured file omits the phrase. `schemaVersion` stays `1.0`.
- The module census names modules nothing else imports, and a module that a changed file stopped importing when another module still imports it. Those lines are facts. They do not add a finding and they do not change exit code 1.
- A confirmed P1 or P2 issue lists the function's callers and callees, at most four on each side. Depth 2 is labeled. A review note, a P3 issue, an unresolved line, and a function with neither a caller nor a callee omit the list. `getattr` is not guessed. The HTML page draws the same names on that issue. Exit code 1 is unchanged. `schemaVersion` stays `1.0`.
- `--changed-only` makes `--fail-on` exit 1 only for a finding whose file is in the git change-set. A finding on any other file stays in the report. A mega-file at line 1 and a lockfile CVE on a changed file still fail the gate. Without the flag, a baseline high still fails the gate.
- `server.json` records the existing MCP server as `io.github.vksvicky/repolens` for package `repolens-audit` at `1.3.1`. The transport is stdio. The command is `uvx --from 'repolens-audit[mcp]==1.3.1' repolens-mcp`. This checkout does not publish the registry entry.
- `repolens badge` writes the packaged 130×20 `RepoLens | audited` pill. It does not fetch a file and the SVG has no script and no external link. `uvx --from repolens-audit repolens` runs the command from the distribution name `repolens-audit`. The Marketplace listing steps for the existing `action.yml` are recorded in `docs/publishing.md`. This checkout does not publish the listing.
- `repolens fix --patch` writes a unified diff for a Fast Brain `http://` URL, a weak TLS token, or a missing gitignore name when the finding has no `# Before` / `# After` example. The file on disk stays unchanged. Any other finding with no example is still refused.
- `repolens export --due-diligence` writes the evidence-pack members plus `secrets.txt`, `cves.txt`, `iac.txt`, and `cycles.txt`. Each list uses facts already on the report. A missing list says `This review did not record this list.` The export does not invent a CVE or a license. `--evidence-pack` does not add these lists.
- `repolens tui` lists P1, then P2, then P3 from a FindingReport JSON file. `o` opens `$EDITOR` at the file and line. `s` appends the same `.repolens-ignore` row as `repolens ignore add`. Opening the browser exits 0 and does not change exit code 1. On Windows it exits 2 and names the Markdown report. The UI is stdlib `curses`.

### Fixed

- Context files sent to the model stay inside the repository. A symlink, or a `docs/` directory that resolves outside the tree, is left out of the excerpt.
- `repolens explain` masks Gitleaks values before a hosted model call, the same way a review does. Private-key blocks and `.env` values stay masked when Gitleaks is not installed.
- A `.local` model host is treated as remote for redaction. Only `localhost`, `127.0.0.1`, `::1`, and `0.0.0.0` receive the pack unchanged.
- Gitleaks drops findings under `skip_paths`. The scanner has no path-exclude flag, so it still reads those trees and keeps the secret values in memory for masking.
- The Markdown and HTML report now count checks done, like the terminal. The AI audit line reads `AI deep audit: 28/52 checks done — Security 17/21 · Reliability 3/4 · Architecture 8/27.`, and the area table has a Checks done column. The executive summary table matches. A band with no checklist questions still shows its percentage.
- The checklist follow-up no longer asks a local model 30 or more questions in one call, which made it stop before the Architecture questions. It now makes one call per band with at most 10 questions each. Each call is saved separately, and the timing row adds the calls together.
- Frontend, accessibility, internationalisation, PWA, and database questions are answered N/A from the inventory when it has no matching files or code, and the model is not asked them. A project with a `sqlite3` store or an HTML template keeps the question open.
- A model "does not apply" answer for ReDoS, transport and TLS, or log injection is reopened when the code uses regular expressions, network calls, or logging. The report gives the reason "Inventory contradicts N/A." A tree without that code gets the N/A from the inventory.
- Each terminal audit row reads `4/27 checks done · N confirmed · N AI suggestions · N unanswered`: the checklist questions answered for that area, not the band score. The band score loses 4 points per unanswered question and stops at 0, so it showed `0%` on an audit that ran. An area with no checklist shows `N% audit score`. The Release gate row and footer use the same words. `schemaVersion` stays `1.0`.
- Fast Brain closes `arch.structure_size`, `arch.readability_complexity`, `arch.duplication`, and `arch.testing` as Closed by a measurement when its file-size, complexity, near-clone, and test-inventory checks ran. A check stays open when its measurement was off. A project `[coverage]` answer still wins. `schemaVersion` stays `1.0`.
- A finished review no longer fails with `Config/usage error: 'utf-8' codec can't decode` when a finding points at a binary file. The mega-file check skips binary files such as a `.coverage` SQLite database, and the finish step and `explain` keep a finding whose file is not UTF-8. `schemaVersion` stays `1.0`.
- A saved coverage closure is not reused when a security, reliability, or architecture pass re-ran live in the same review. `schemaVersion` stays `1.0`.
- The Scope row says why files went to the model: a change-set pack, a highest-priority cap, a full pack, or AI skipped. `schemaVersion` stays `1.0`.
- The terminal summary names each row: Release gate, the three audits as checks done, Checklist & tools, Scope with file kinds and skip rules, and Duration. A model note whose file is `N/A` is dropped. For developers with no confirmed items points at What breaks when Plan to fix is empty. `rawTotalFindings` includes coverage-closure findings. `schemaVersion` stays `1.0`.
- The terminal summary is seven rows: Gate, the three bands, Coverage, Scope, and Duration. Each band is one line of score, findings, notes, and open questions. Per-pass timings stay in the report. `schemaVersion` stays `1.0`.
- The terminal band row says Review score, Findings, Model notes, and Open checklist questions. The Findings total row is Security, Reliability, and Architecture added together. The written report table has an Open questions column. Gate confidence is named as the lowest band score, and review completeness is named as the checklist fraction. A low band with no open questions says the model score was already under 70%. `schemaVersion` stays `1.0`.
- The terminal band row lists confirmed items before open questions, and it says those questions are not findings. The Confirmed row is the Security, Reliability, and Architecture findings added together. A missed auth, upload, concurrency, or error-recovery question is marked out of scope when the inventory has no matching surface, and it stays open when that surface is present. Finding verification and diagram render log a swallowed error with the traceback. `schemaVersion` stays `1.0`.
- A coverage-closure N/A that says the repository has no source code, a single README, or only one file is reopened when the inventory has source or more than one file. Coverage closure is checked against the inventory after it answers. The closure prompt names those inventory facts. A vacuous architecture pass uses the architecture checklist only, so a missed security or reliability question does not keep that pass at 0%. `src/repolens/report_html.py` and `tests/test_report_trust.py` stay under the 500-line mega-file cap. `schemaVersion` stays `1.0`.
- Fast Brain finishes a JavaScript line that has an unmatched backtick and backslashes. That line no longer stalls the review. Inventory also skips `.obsidian` plugin trees, the same way it skips `.vscode`. `schemaVersion` stays `1.0`.
- `--git-diff` sends the change-set code files to the model, including a changed file outside the top `max_files` pool. A checklist N/A that says the repository has no code, or no CI, is reopened when the inventory has source or a workflow. The change-set row says how many paths changed. It does not say the model packed every one of those paths. `schemaVersion` stays `1.0`.
- A checklist question stays out of Tied to a finding when no surviving finding maps to it. The row says no finding in this report covers that question. `schemaVersion` stays `1.0`.
- "Same issue, counted once" appears only when a confirmed Critical or High item is still in the report. A leftover scanner tally does not claim extra copies of an issue the reader cannot see. `schemaVersion` stays `1.0`.
- Chart labels, the collapsed-section count, and a review-note chip use the page text color, so they stay readable when the report is in dark mode. `schemaVersion` stays `1.0`.
- An inventory contradiction moves that checklist id out of Out of scope and into Open, with “Inventory contradicts N/A.” as the reason. Review completeness no longer counts that false N/A as closed. `schemaVersion` stays `1.0`.
- Two model notes on the same file and line collapse to one when one title is a prefix of the other. The checklist category (`sec.`, `rel.`, or `arch.`) stays. An invented category does not replace it. Identical titles stay so the later rename can still tell them apart. A model note still cannot replace a confirmed finding.

### Changed

- `repolens init` asks before it overwrites an existing user config. Yes shows the current provider, model, and base URL as the defaults for the next answers. No leaves the file. `--force` still overwrites without asking. `schemaVersion` stays `1.0`.
- The model pack skips Markdown and `docs/assets` preview files, so those files do not use a `max_files` slot. A `rel.*` note is Reliability (P2), the same way a `sec.*` note is Security (P1). `schemaVersion` stays `1.0`.
- A review note whose code example is only the omitted-example placeholder does not render that fence. A real example still does. `schemaVersion` stays `1.0`.
- Plan to fix puts a confirmed Critical or High under Fix before launch. A confirmed Medium or Low goes under If time permits and does not fail the release. A Medium or Low card says "if time permits", including a mega-file. A launch timing on that rank is rewritten. "after launch" stays. A Critical or High keeps its timing. The JSON audience lines for architects and developers are plain text. The Markdown keeps the links. An unanswered question says Security, Reliability, and Architecture. `schemaVersion` stays `1.0`.
- A band score says how many open questions lowered it. The written report names those questions on the same row as the percentage. The terminal gives the count and leaves the names under Review questions. Each open question lowers that band by 4 points. A confirmed Medium does not. The gate formula is unchanged. `schemaVersion` stays `1.0`.
- The terminal summary puts each area's audit percentage on that area's row. Security, Reliability, and Architecture no longer repeat as separate percentage rows. Gate confidence stays its own row. `schemaVersion` stays `1.0`.
- Each rank in the summary states the release result in the same phrase. A confirmed Medium reads “2 Medium — does not fail the release.” A model rank reads “1 High, 4 Medium — does not fail the release.” The terminal shows those as two rows, Confirmed and Model rank. Only a confirmed Critical or High fails the release. The gate formula is unchanged. `schemaVersion` stays `1.0`.
- The complexity chart names the configuration titles it uses: `complexity.hotspot_limit`, `complexity.top_n_ai_explanations`, `complexity.cyclomatic_high`, and `complexity.cognitive_high`. The last two are the High cutoffs (defaults 20 and 25). The chart line is `complexity.cognitive_high`. `schemaVersion` stays `1.0`.
- The complexity list is titled Highest cognitive scores. The summary prints `complexity.hotspot_limit` and `complexity.top_n_ai_explanations`. The chart line is labeled as the cognitive High cutoff (25). `schemaVersion` stays `1.0`.
- The disclosure marker sits on the same line as the section title. Security, Reliability, and Architecture name how many confirmed findings and review notes that section holds, so a collapsed section still says whether it has issues. `schemaVersion` stays `1.0`.
- Two model notes on the same line collapse when one title is a prefix of the other regardless of letter case. Each HTML section is an open disclosure a reader can collapse. The sticky contents list still jumps to that heading. `schemaVersion` stays `1.0`.
- Slow Brain refactor detail is sent only for a High-band hotspot (cyclomatic above 20 or cognitive above 25). A Medium hotspot stays on the complexity table. The summary row is labeled Medium, not Above Medium. `schemaVersion` stays `1.0`.
- The complexity summary names the active cutoff beside each number and splits Medium from High. A hotspot row names its band. Medium does not enter Plan to fix. `schemaVersion` stays `1.0`.
- An out-of-scope answer that denies a licence, docs, workflow, container, Terraform, action, or config file already in the Fast Brain inventory is dropped. “No evidence of … vulnerabilities” is a clean bill, not out of scope. When the model saw fewer files than the tree, Out of scope says so. `schemaVersion` stays `1.0`.
- `./scripts/selfdog-review.sh` writes a review of another tree to that tree's `reports` folder. A review of this checkout stays in `reports/selfdog-deep`.
- For architects and For developers name this run: cycles, unreferenced modules, the top complexity hotspot, confirmed fixes, and changed files with no importing test, each with a link. For leadership names the release gate, the confirmed items, the review notes, and review completeness. The AI deep-audit line sits in Gate verdict. The scanner-gate repeat and the quality-scorecard principle table are gone. Durability gaps no longer mention `coverage:` lines. `schemaVersion` stays `1.0`.
- A list of ten names or fewer is a package tree in Markdown and HTML: Unreferenced modules, Change-set scope, and Changed with callers, no importing tests. A longer list stays ten names and `(+N more)`, folded in HTML. JSON keeps the flat list. `schemaVersion` stays `1.0`.
- The For product table links Security, Reliability, and Architecture to their sections. The quality scorecard names up to three files on a non-zero row and states the mega-file threshold. Unreferenced modules include one sentence: no static in-repo import points at them, and that is not a gate failure. `schemaVersion` stays `1.0`.
- Module dependencies shows a removed import as a table, fewest remaining callers first, with four names and `(+N more)`. Unreferenced modules longer than ten names are a bullet list, ten names and `(+N more)`, folded in HTML. The JSON lists stay complete. They are not findings. `schemaVersion` stays `1.0`.
- A finding is a heading, one meta line, Why, and Fix. The repeated band, seriousness, fingerprint, and occurrence glosses stay once, under Finding fields. Review notes omit the flowchart. HTML folds a band’s review notes when there are more than three, or when that band has notes and no confirmed item. `schemaVersion` stays `1.0`.
- The report is read in four acts: the gate and Plan to fix, then What breaks and the three bands, then scanners and health, then Review questions and the audit trail. Plan to fix groups confirmed work into Fix before launch and If time permits, then complexity. HTML folds the long caller, out-of-scope, and change-set lists and keeps every line in Markdown and JSON. `schemaVersion` stays `1.0`.
- A report names the bands Security, Reliability, and Architecture. An issue heading reads `Security · Medium`. The stored field `priority` stays `P1`, `P2`, or `P3`, and `schemaVersion` stays `1.0`. The Review questions section lists open questions as the checklist. A question tied to a finding, closed by a measurement, closed by a review note, or marked out of scope names that source. The id in parentheses is the coverage row.
- The command atlas, the which-command page, and the README command table name `repolens graph map`. The README table also names `repolens breaks`. A review does not write that map.
- CI docs show Nuclei and OWASP ZAP as imported SARIF. RepoLens does not run either tool. The scanner catalog stays Gitleaks, Semgrep, OSV, Trivy, and Checkov. The same fact is on the scanner page, the command atlas, the which-command page, the FAQ, the sample report, and the selfdog menu.
- The compare note records one Understand export of this repo: 1,008,838 lines, with project totals that include generated reports and vendor JavaScript. The terminal states the gate and the blocker count. The report holds the evidence.

## [1.3.1] — 2026-12-07

Published as `repolens-audit==1.3.1` when the `v1.3.1` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tags `v1.3.0`, `v1.2.0`, `v1.1.1`, `v1.1.0`, or `v1.0.0`. `schemaVersion` stays `1.0`.

### Fixed

- Eleven functions that sat over the cyclomatic high band are split, so those scores no longer fail the release gate. The limits are unchanged.
- The README icon is the stacked-plate logo. The banner and the badge use that same slate and blue.

## [1.3.0] — 2026-12-07

Published as `repolens-audit==1.3.0` when the `v1.3.0` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tags `v1.2.0`, `v1.1.1`, `v1.1.0`, or `v1.0.0`. `schemaVersion` stays `1.0`.

### Added

- The README and the PyPI page show the RepoLens icon.
- An imported SARIF result keeps the first code path on the issue (`codeFlow`). A step outside the repository is dropped. At most 12 steps are stored, and a longer path keeps the first and last step with a note for the ones cut. Markdown numbers the steps. The HTML page draws them as a trace on that issue. `schemaVersion` stays `1.0`. The scanner catalog is unchanged.
- Fast Brain checks agent rule files for hidden Unicode, a download piped into a shell, and an instruction that sends `~/.ssh` or `~/.env`. It checks `.mcp.json` and `mcp.json` for a hardcoded secret or an `http://` server. Loopback URLs and ordinary rule prose stay quiet.
- `repolens mcp config` prints the RepoLens MCP server entry. It writes `.cursor/mcp.json` or `.mcp.json` only when `--write` is `cursor`, `claude`, or `both`. The MCP server also exposes `repolens_what_breaks`.
- A Slow Brain prompt includes the newest local feedback-down notes, capped at 12 entries and 1,500 characters. Notes with no text are left out.
- The HTML report draws a checklist bar (answered, out of scope, not answered, plus one bar per band) beside the checklist coverage line, and a cognitive-complexity bar for the top hotspots under Complexity. A blue bar is a function in this diff. The line is the cognitive threshold. The pictures restate the report numbers. They are not a safety score, and they do not change severity counts or exit code 1.
- `repolens breaks` lists the files that import a git change, the files that usually change with it and are missing from the diff, and the test files that import it. A review with a git change-set writes the same facts in the terminal and in the Markdown, JSON, and HTML reports. The lists are facts. They do not change the severity counts or exit code 1.
- A review report leads with the deterministic gate (scanners and Fast Brain, critical and high only) and then checklist coverage. The percentage is how much of the checklist was answered, not a safety score and not a commit or push decision. Commit go/no-go and push go/no-go are left off the report. The import-graph table lists modules, packages, cycle groups, and cyclicity whenever the import graph ran.
- `repolens graph map` prints a dependency outline, a package rollup, and communities from the import graph. A review does not write that map. The command does not change severity counts or exit code 1.
- A review with a git change-set names changed Python files that have callers and no importing test, and the HTML page draws one strip per file: callers and tests point at the change, and a missing companion is a dashed link the other way. A `--full` review stores a cycle cut of at most ten modules, and the HTML page draws that cut. The pictures are facts. They do not change severity counts or exit code 1.
- A structural finding recommends a design idea, such as single responsibility or keeping it simple, and leaves the shape of the change to the project. A code block on a design finding is an illustration, and the code under review is labeled as such. A missing gitignore name stays evidence, not a required pattern list.
- The terminal summary names how many checklist questions were not finished and points at the Checklist section. It does not print each question again.

### Fixed

- When the release gate has passed and nothing is confirmed, the opening says the gate passed and that the model’s notes are a reading list. Those notes do not hold the release. High and Medium on a note are labeled as the model’s rank.
- Checklist types live in their own module, so coverage and coverage evaluation no longer import each other.
- Long modules and long functions in the report writer, coverage check, and change-set picture are split so they sit under the existing Fast Brain limits. An expected path check logs the error it handles. A repeated layout number has a name. The limits themselves are unchanged.
- A SARIF path step is stored as one line, so a newline in the tool's message cannot split the path list.
- The leadership sentence names each area once, as in "5 items in P2 Reliability and 4 in P3 Architecture." Model notes that share a title gain the function name at that line.
- Near-duplicate findings keep a confirmed measurement over a model note. Source order is scanner, then graph, then architecture, then Fast Brain, then the model. A higher model severity does not replace the measurement.
- The selfdog menu asks for a choice from 1 to 7, including `whole`.
- The opening states a clear release gate once, in the leadership reading. The trailing release-gate bullet is gone. The architect reading and the developer reading are one sentence each.
- The report no longer carries a theme list. Checklist is the coverage record in the JSON, Markdown, and HTML files. Module dependencies stays after Change-set scope in the HTML page, the same place as in Markdown. An unanswered checklist question appears once in Durability gaps. The terminal summary prints checklist coverage, such as 40/52 (77%), on the review-completeness line.
- Checklist band bars are labeled with counts, such as 18/27, so they are not read as the penalized band confidence percentages. Complexity hotspot names are shown in full, and the chart widens so the name and the cyclomatic / cognitive pair both stay inside the picture.
- A checklist line leaves Durability gaps once that question is answered or out of scope, so the list matches Checklist → Not answered.
- A model note whose file is not in the repository is dropped. Checklist coverage is the share of items answered or out of scope, and a missed item lowers its band once. The import census is headed Module dependencies.
- Testing inventory names how many changed files have callers and no importing test, and it shows a line-coverage percent when a coverage report is already in the tree. The supply-chain scan asks Trivy for component licenses. A dirty tree is labeled as not a clean tagged commit. Concurrency, error recovery, and observability are not closed as out of scope just because a small diff pack did not include them. The JSON summary counts confirmed items and review notes separately, and `diffStatus` is filled from the diff tag before the file is written.
- The import-graph census stays in the report when the tree has no cycle groups. A Metrics "Why" link is written only when the report has a "Why a score is low" section. OSV or Trivy answers the supply-chain checklist item. The 1–10 score question does not apply, because this review does not emit those scores. A git change-set stores `diffStatus` as `new` or `baseline` on each issue. A model note that calls a file a mega-file is dropped when Fast Brain counted none.
- A model note on the same file and line as a Fast Brain finding is dropped, so it cannot raise that finding's severity. The opening line names the gate, the confirmed items, and the review notes separately. Leadership, product, architects, and developers each get their reading. A security category stays in P1. A checklist answer that describes a defect, or a supply-chain answer of "does not apply" after OSV or Trivy ran, is not closed as out of scope. A note that the project has no tests is dropped when Fast Brain counted test cases. "See Checklist" names the checklist section. An empty Structural heading and an empty Review notes section are omitted. A new untracked file is part of the git change, and a blast-radius neighbour is not labeled as a git path or as new in the diff.
- The Markdown report, the JSON report, and the HTML page show the same issue fields. Model notes include the explanation, impact, fix, and code example. The HTML page lays those out as cards.
- The summary, the Markdown report, the HTML page, the board summary, and the JSON `brief` share one set of facts, written for each reader. Everyone gets whether to call the code good. Leadership and non-technical readers get what was confirmed and what the model asked a person to read. Product gets Security, Reliability, and Architecture with a next step. Architects get those sections as P1, P2, and P3. Developers get each item with its file, seriousness, and whether it is confirmed or a review note. The release gate still fails only on a confirmed critical or high item.
- The source line names the place the code was reviewed: a local folder, local git, or the host (GitHub, Bitbucket, GitLab, Azure DevOps, Hugging Face, or another hostname). It is not labeled Git for every tree.
- `./scripts/selfdog-review.sh full` reviews Security, Reliability, and Architecture. The model sees the git change set, and the scanners see the whole tree. With no change set, the model sees the whole tree. `changed` and `short` are Security only. `whole` is the long whole-tree run. The terminal prints one summary table. The Markdown report, the HTML page, and the JSON `brief` keep the longer readings.
- The summary and the report open with the gate result: passed with zero blockers, or failed with the blocker count, then the confirmed items and the AI review notes as separate counts. The rows are labeled P1 Security, P2 Reliability, and P3 Architecture. Seriousness is counted separately for confirmed items and for review notes. The terminal summary stops at that table. Each issue is written once, in the Markdown report, the JSON report, and the HTML page. Each issue card draws that flowchart as a picture and shows the current code beside the recommended code. Checklist, scanners, and the other long sections stay under Detail for developers.
- While the scanners run, one status line names the tools still running and the elapsed time. A new line is printed when a tool finishes. Fast Brain prints its result as soon as that pass finishes, including while a scanner is still going.
- The summary and the metrics table keep each activity's time on its own row: Fast Brain, each model pass (wait before the first word, then writing), and the scanners. A saved pass says it was not run again. Those rows are not added into one model time.
- The HTML page keeps a contents pane on the side. The tags at the top jump to Security, Reliability, and Architecture. Each of those sections, Plan to fix, and Durability gaps opens with a sentence that says what the section is. A band the model did not review says so.
- Model notes are listed in the P1, P2, and P3 sections. The HTML page colors each section and each severity the same way as the legend.
- `repolens export --report-html <path> --explain` shows the current code beside the recommended change, with a diagram between them. It reads the reviewed tree and does not call the model. `./scripts/selfdog-review.sh explain` is that choice.
- An unanswered production-readiness question names the 1–10 scores it asked for. The gate-confidence sentence sits with the summary table and names that row. `repolens export` prints the file it wrote, and it does not print the input report again.
- The HTML page is labeled HTML report, next to the Markdown report and the JSON report. The files the last review named as too long or too tangled are split: the HTML cards, the scanner overlap, the CLI summary tests, the wait heartbeat, the false N/A check, the architecture boundary check, the Cargo workspace reader, the learn-note narrator, and the git-diff pack.

### Changed

- Install lines, the Action pin, and the container examples name `1.3.0`.
- The PyPI page, the plain-language guide, and the command atlas name Fast Brain, Slow Brain, and the scanners, and say what each one checks. Slow Brain time is the model reading each new prompt and then writing the answer.
- The model a reader should run is chosen after the local-versus-BYOK benchmark. The recommendation is written in the repo once those rows exist. Until then the FAQ and the setup guide say what fits a machine and where the code is allowed to go, and they do not name a winner.

## [1.2.0] — 2026-11-19

Published as `repolens-audit==1.2.0` when the `v1.2.0` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tags `v1.1.1`, `v1.1.0`, or `v1.0.0`.

The public contract from `1.0.0` stays: the command is `repolens`, exit codes stay 0 through 4, report `schemaVersion` stays `1.0`, and the scanner catalog stays Gitleaks, Semgrep, OSV, Trivy, and Checkov. The hashed Semgrep plugin locks stay `1.181.0`.

### Added

- `repolens export <report.json> --report-html <path>` writes one self-contained HTML file for the full P1–P3 gate report. It does not use pandoc, and it does not call the network. The board summary and the diff-audit page stay as they are.
- `./scripts/selfdog-review.sh` opens a numbered menu. Each row shows the choice, a short description, and the command. `full` writes the HTML file after the review. `html` converts a report you already have.
- `repolens export --evidence-pack --executive-summary` puts `executive_summary.md` or `executive_summary.html` in the evidence zip. The zip still builds when pandoc is absent and still leaves out `audit.pdf`.
- `docs/ci.md` shows how to import ast-grep and KICS SARIF. Neither tool joins the scanner catalog.

## [1.1.1] — 2026-11-19

Published as `repolens-audit==1.1.1` when the `v1.1.1` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tags `v1.1.0` or `v1.0.0`.

The public contract from `1.0.0` stays: the command is `repolens`, exit codes stay 0 through 4, report `schemaVersion` stays `1.0`, and the scanner catalog stays Gitleaks, Semgrep, OSV, Trivy, and Checkov. The hashed Semgrep plugin locks stay `1.181.0`.

### Fixed

- The publish job checks the registered `--bitbucket-insights` flag. Rendered `review --help` can drop that flag on a short terminal, which stopped tag `v1.1.0` from reaching PyPI.

### Changed

- CodeQL init, autobuild, and analyze use the v4.39.1 commit.
- The PyPI publish action uses the v1.14.3 commit.
- The GHCR workflow uses `docker/setup-buildx-action` v4.

## [1.1.0] — 2026-11-19

Tag `v1.1.0` was pushed. PyPI did not publish it: the help-text check failed on GitHub Actions. Do not move tag `v1.0.0`. The package that publishes is `1.1.1`.

The public contract from `1.0.0` stays: the command is `repolens`, exit codes stay 0 through 4, report `schemaVersion` stays `1.0`, and the scanner catalog stays Gitleaks, Semgrep, OSV, Trivy, and Checkov.

### Added

- `repolens export <report.json> --bitbucket-insights <path>` and `repolens review --bitbucket-insights` write `bitbucket-insights.json`. CI posts that file. RepoLens does not call Bitbucket. `repolens audit` does not grow the flag.

### Fixed

- The summary no longer says Critical or High tool rows were "not retained." Model notes stay in the report and do not change those counts. A repeated scanner issue is one line: "Same issue, counted once."

## [1.0.0] — 2026-11-06

Published as `repolens-audit==1.0.0` when the `v1.0.0` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tag `v0.1.6.post1`.

This version freezes the public contract until `2.0.0`: the command stays `repolens`, exit codes stay 0 through 4, report `schemaVersion` stays `1.0`, and the scanner catalog stays Gitleaks, Semgrep, OSV, Trivy, and Checkov. A new flag may be added. Removing a flag, changing an exit code, or renaming a report field waits for `2.0.0`. The package classifier is Production/Stable.

### Not in this promise

- Stream token counts ([#146](https://github.com/vksvicky/RepoLens/issues/146)) and the benchmark row writer ([#147](https://github.com/vksvicky/RepoLens/issues/147)).
- Bitbucket Code Insights JSON and Bitbucket pull-request comments.
- A full-report HTML page ([#163](https://github.com/vksvicky/RepoLens/issues/163)), the executive summary inside the evidence zip ([#164](https://github.com/vksvicky/RepoLens/issues/164)), and ast-grep and KICS SARIF fixtures ([#165](https://github.com/vksvicky/RepoLens/issues/165)).
- A `--gitlab` clone flag. Clone stays `repolens review --git-url`. vLLM and TGI stay `openai_compatible`. The scanner catalog does not grow.

## [0.1.6.post1] — 2026-11-01

Published as `repolens-audit==0.1.6.post1` when the `v0.1.6.post1` tag is pushed. This is a documentation follow-up to `0.1.6`. A version written `0.1.6a1` would sort before `0.1.6` and would not replace the project page. Do not move tag `v0.1.6`.

### Changed

- The project page lists install, commands, and documentation once. The guided-review link opens the file on GitHub.

## [0.1.6] — 2026-10-30

Published as `repolens-audit==0.1.6` when the `v0.1.6` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tag `v0.1.5`.

### Fixed

- A local-UI demotion no longer fires because the finding says "desktop" or "displays". It still requires a widget phrase, a data exposure, and no network or IPC path. `text field` and `label.text` stay on both sides of that check.

### Changed

- The private-GPU recipe no longer sets `REPOLENS_API_KEY` to a placeholder word. A server that ignores the key still needs a non-empty value. A server that checks the key needs the real one.

## [0.1.5] — 2026-10-30

Published as `repolens-audit==0.1.5` when the `v0.1.5` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tag `v0.1.4`.

### Added

- `repolens export <report.json> --gitlab-codequality <path>` and `repolens review --gitlab-codequality` write GitLab code-quality JSON. Scanner and Fast Brain rows with a safe path and line are included. An LLM row is included only when its location was verified. The GitLab CI example publishes that file as the merge-request code-quality report.
- `repolens hook fast` runs Fast Brain before a commit, fails at MEDIUM, and leaves the report in a temporary directory. `.pre-commit-hooks.yaml` exposes it as `repolens-fast`. It does not run scanner binaries. A project with CI triage still fails this hook on a Fast Brain medium finding.
- [setup-ai-and-scanners.md](./setup-ai-and-scanners.md) has a private-GPU recipe for vLLM and Text Generation Inference on `openai_compatible`.
- `[deep] dspy_program` can point at a compiled instruction file, or a directory of `p1.json`, `p2.json`, `p3.json`, and `coverage.json`. A loaded file replaces the stock format sentence for that pass and changes the pass-cache key. The review does not import DSPy. A file that fails validation stays on the stock sentence and is recorded as `rejected`. A project `.repolens.toml` cannot set this path unless `--trust-project` is on.
- `scripts/dspy_compile.py` can compile that file. A live run prints the configured provider and model, then calls DSPy `COPRO` (instruction only, no demos) on the synthetic fixtures under `tests/fixtures/dspy/`. Install `dspy` by hand for that run. It is not a package dependency, and CI does not call a model.
- `./scripts/selfdog-review.sh` runs the full combined review of this checkout. It imports this checkout's `src` even when the dev install points at another tree. Set `TARGET` to review another tree. The report still lands in `reports/selfdog-deep/`. [which-command.md](./which-command.md) names what that run already records.
- [ci.md](./ci.md) has the pull request command and the weekly or monthly audit for GitHub Actions, Jenkins, Bitbucket, GitLab, CircleCI, Azure DevOps, and Buildkite.
- A local-only UI data exposure is demoted and tagged `attack_surface=local_ui` when the finding has no network or IPC path. The same title clusters across files. Turn it off with `[deep].fp_calibrations` key `local_ui_attack_surface`.
- `scripts/repolens_benchmark.py` runs the scanners-only control on `tests/fixtures/benchmark/` and can print a before/after table from two JSON rows. `--arm local` and `--arm byok` check the provider and stop until the row writer lands. The script is not a `repolens benchmark` command. [benchmark.md](./benchmark.md)

### Changed

- The GitHub code-scanning example uploads the SARIF file from the Action run. It does not start a second review.
- `--scanners off` stays off when the run is scanners-only, including `--preset pr`.
- The Semgrep install pin is 1.181.0, including the hashed plugin locks and the `scanners` extra.
- The phase index records the DSPy instruction file as done. The open track is the benchmark, which is not on `main`.
- The phase index records local-UI calibration as done. The benchmark control, fixture, script, and summary are on `main`. The row writer and stream token counts stay open.

### Fixed

- Coverage closure records its pass timing in a helper, so `_apply_coverage_closure` stays under the 80-line function span.
- A large-function explain logs a parse or read failure with the traceback. The retry-pass tests live in their own file, so the resume tests stay under the 500-line file check.
- The resume and retry tests share one deep-pass stand-in, so that setup is no longer a copied block.
- `repolens explain` for a large-function finding reads that function's steps from the file and does not call the model. The diagram lists those steps. Moving the whole function into another file does not clear the span.
- The docs linked from the PyPI page install the published package. Local learning describes the store that ships. Notes that were never committed are no longer named as if they were in the repo.

## [0.1.4] — 2026-10-23

Published as `repolens-audit==0.1.4` when the `v0.1.4` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tag `v0.1.3`.

### Added

- Every report records Python process peak RSS. The figure is this process, not the Ollama model and not OS memory pressure.
- `[model] memory_ceiling_mb` can hint, or stop with exit 2 when `memory_abort` is true, before the model starts. A local `32b` tag on a machine under 24 GiB prints a notice and continues.
- Scanners and Fast Brain run together. Supply chain waits until the scanner call has returned. Each scanner that ran records `durationSeconds`, and the report prints one scanner-time line.
- Each Slow Brain pass records queue wait, time to the first token, and generation time. A resumed pass leaves those fields empty. `repolens plan` adds the last first-token sample for this model on this tree, and says when there is no sample. `chars_per_pass` stays 100,000.
- Fast Brain reads each reviewable file once for the per-file checks. Excerpt and search-index reads stop after the character cap. Unset `[fast_brain] parallel_workers` leaves one CPU core free and never uses more than eight.
- Semgrep 1.180.0 and Checkov 3.3.9 plugin installs use hashed requirement locks (`pip --require-hashes`), so dependencies are pinned as well as the named wheel. Locks are CPython 3.12. The Docker image installs the matching linux Semgrep lock instead of the unhashed `scanners` extra.
- [for-everyone.md](./for-everyone.md) explains the review, the score, and the fixed checker list for someone who will read a report and not run the tool.
- A cancelled review continues from the saved passes. The progress line shows file checks done, still to go, and a percentage. A pass stopped mid-write starts again. A saved pass whose files no longer match says so and runs again.
- `./scripts/coverage.sh` runs the full pytest suite and writes a line-and-branch coverage report to the terminal, `coverage/html/index.html`, and `coverage/coverage.xml`.
- Fast Brain clean-code checks, for Python and for JavaScript, Go, and Rust: eager log formatting, credential names passed into a log or print, handlers that drop the traceback, functions with 7 or more parameters, a repeated numeric literal, and a boolean parameter the function branches on. The architecture playbook keeps boundary logging and Demeter chains as reviewer judgments.

### Changed

- The status line on the PyPI page links the sample report and the docs to GitHub, so those links open the files instead of a missing path on pypi.org.
- The report title, the first summary line, and the summary table name the reviewed project, its path, the git branch and revision, and whether that tree is dirty. A Fluida review no longer looks like a RepoLens self-check.
- `run_review` takes a `ReviewRun`. Review, sentinel, and architecture pass one run request from the command through flag checks into that call.
- Deep-pass helpers take a `DeepJob` instead of repeating the same root, config, and progress arguments.
- Heuristic, explain, feedback, plan, and model-lock entry points take one argument object (`RunHeuristics`, `PlanDeepPasses`, `RunExplain`, `RecordFeedback`, `PassKey`, `ModelLockOptions`) instead of a long parameter list.

### Fixed

- The PyPI page links the sample report and the docs to GitHub. `report.py` and `run_support.py` are back under the 500-line bar. A VmRSS value that is not a number is logged and skipped. The learn-note drift check uses a temporary tree, so it still names stale, missing, and extra notes when the local notes folder is absent.
- A saved deep pass does not read source excerpts or outlines again. A pass whose files changed still does.
- A file that repeats many unnamed numbers is one Low, not one Low per number. Colour and coordinate literals in drawing code were filling the report.
- The unused issue fixture copied into `tests/test_deep.py` is gone, so Fast Brain no longer reports a near-clone against `tests/test_deep_merge.py`.
- The Azure Sentinel pack builds tenant, subscription, and secret findings in shallow helpers, so the scanner is not deeply nested.
- Handlers that catch an expected error and continue with a fallback now log that error at debug with the traceback.
- Repeated numeric literals used as exit codes, preview caps, timeouts, and read sizes are named constants.
- Fast Brain does not treat a parameter whose default is a function call, such as a Typer option, as a long parameter list or a boolean flag. A plain `bool` the function branches on still is.
- A model pass now stops at the `--timeout` you set, even while text is still arriving. The progress line says the model is writing, how fast, and that Ctrl+C keeps finished passes.
- An aborted review says which pass finished. It does not say the whole AI audit never ran.
- The architecture note explains what zones Z0–Z5 mean, what may cross each boundary, and why. Remotes and scanners are current zones, not dashed future boxes. The student note uses the same names.
- The student guide calls the Fast Brain pool 8 threads, names `repolens audit`, and lists the hygiene rules and near-clone defaults.
- XML namespace URLs, including Garmin Connect IQ, are not treated as insecure HTTP. Files named `test_*.py` are treated as tests.

### Fixed

- `arch.blast_radius` is answered from the git change-set when one exists, and with a concrete N/A when the run has no change-set. A project coverage seed still wins.

## [0.1.3] — 2026-10-11

Published as `repolens-audit==0.1.3` when the `v0.1.3` tag is pushed. PyPI Trusted Publishing and GHCR both run on that tag. Do not move tag `v0.1.2`.

### Fixed

- Provenance URLs drop userinfo, query, and fragment so forwarded reports do not keep access tokens. `git@host:path` and `ssh://` URLs are left unchanged.
- A command that contains a backtick is fenced in the Markdown provenance section. JSON `command` and `expandedArgv` stay plain strings.
- `plugins install` checks the Semgrep 1.100.0 and Checkov 3.3.9 wheel SHA-256 before pip runs. A mismatch never reaches pip. Semgrep on any interpreter other than Python 3.9–3.11 fails closed with an explicit message, before download.
- The slim image checks the linux gitleaks, osv-scanner, and trivy archives against the plugin catalog before extract. The image build does not import `plugins.py`.

### Changed

- Reports state that Slow Brain files are capped at 200 by default and are not the whole tree
- First-week and `repolens which` docs name industrial PR CI as `repolens review --preset pr --path . --ci --fail-on HIGH`. `repolens which pr` prints the preset command and does not add `--ci` or `--fail-on`.

## [0.1.2] — 2026-10-10

Published as `repolens-audit==0.1.2` (tag when ready; does not auto-push).

### Added

- M1 adoption: golden sample report (`reports/samples/`), SARIF unification recipe, `repolens audit` alias (release + ratchet + verify)
- Plan / pre-flight estimate lines name BYOK vs Ollama air-gap class; setup/FAQ lead with cloud BYOK as daily path
- M2: `repolens export --evidence-pack` — timestamped M&A zip (Markdown/JSON/SARIF/SBOM/provenance)
- M2: `repolens export --executive-summary` — 2-page board MD/HTML (traffic lights, top C/H, attestation)
- M2: `repolens diff-audit --format md|html` — client one-pager (closed / new / debt drift)
- M3: `repolens fix <fingerprint> --patch|--interactive` — grounded single-file remediation (refuses multi-file self-heal)
- M3: `repolens blast-radius <path|module>` — transitive consumers, % of graph, boundary hits, test density
- M3: `repolens view [report.json]` — zero-dep local HTML viewer (filter + remediation + cycle SVG)
- M3: `repolens portfolio --paths-file repos.txt` — offline multi-repo scanners batch + `index.md` rollup
- M4: workspace graph detection (pnpm/npm/Cargo/go.work) merged into repo graph (#113)
- M4: `fintech` / `healthtech` compliance overlays (`[packs] overlays = […]`) (#114)
- M4: VS Code “RepoLens Architecture” cycle side panel (CLI-backed) (#115)
- M4: official slim `Dockerfile` + `docs/docker.md` for GHCR / air-gap CI (#116)
- M5: GHCR publish workflow on `v*` tags (`ghcr.io/<owner>/repolens`); first-week operator recipe (#117–#120)

### Changed

- Tracker: M1–M4 complete on `main`; active program **M5** (release hardening & distribution); sole parked item remains #91 (#17b)
- CI docs: default PR path points at `--preset pr`; `audit` reserved for release due diligence

### Fixed

- CI: wrap long assertion in `tests/test_llm_parse.py` (Ruff E501); Publish workflow now runs Ruff + Pytest before upload; `scripts/ci-check.sh` + optional pre-commit Ruff hook

## [0.1.1] — 2026-10-09

Published as `repolens-audit==0.1.1`.

### Added

- Robust product: coerce null/empty Critical/High `impact`/`codeExample`; normalize `coverage:` gaps; gate insulation so packaging-degraded passes mark **INCOMPLETE** / UNVERIFIED instead of collapsing the gate to 0%
- `--preset pr|changed|release` and `--retry-pass` (aliases `p1`/`security`, `p2`/`reliability`, `p3`/`architecture`) with per-pass cache skip on resume
- Deterministic vs AI report blocks; schema immunity tests; FAQ + `docs/
- Fast Brain: large-function spans (`heuristic.large_function`) and insecure HTTP / weak TLS hints (`heuristic.transport_tls`), with XML/JSON schema namespaces skipped
- Trivy registry env forwarding, secret redaction (needles length ≥ 3), and optional iterative `trivy image` refs (`[scanners.trivy]`)
- Architecture DSL `forbidden_imports`, `strict`, and `allowed_imports: ["*"]` open-layer wildcard
- SCIP JSON ingest, JS/TS relative import path resolution, and `[graph]` tree-sitter extra; `analyse_repo_graph` merges sources (`analyse_python_graph` remains)
- Content-aware `role_packs` sniff (first 4KB) and hybrid P3 packing for import-cycle modules (full bodies); still opt-in, default off
- `repolens journal` human post-mortem (pass/queue durations, verify counts, `--resume` hint); JSON keeps millisecond integers

### Changed

- `repolens check architecture`, ratchet, baseline, MCP, and review collect use the merged repo graph
- Deep pass cache keys include `pack_mode` and per-file pack modes so outline/hybrid never cross-resume
- Degraded-pass detection for gate metrics uses pipeline execution state, not model-authored `durabilityGaps`
- Near-clone heuristic suppresses multi-line Python `from … import (` regions; metrics explain text split to `metrics_explain.py`

### Fixed

- Selfdog heuristics: mega-file `metrics.py`, large `_drive_planned_passes`, modes↔review import near-clone

## [0.1.0] — 2026-10-06

Published as `repolens-audit==0.1.0`. Does not claim a Metis-style token cut; `role_packs` journal numbers are in metis-agent-comparison.md.

### Added

- `repolens graph breakup` — candidate cycle cuts; `--omit-edge importer:imported` previews cyclicity without editing files
- `repolens baseline set` also stores optional `metrics` (`boundaryViolations`, `complexityHotspots`, `nearClonePairs`); `check --diff` and `review --ratchet` fail independently if any stored field rises (old files without `metrics` stay cyclicity-only)
- `repolens hotspots --since` — git churn table (path, commits, lines added/deleted); `--format json`
- Unpacked VS Code / Cursor client in `editors/vscode/` — save runs `repolens check --format sarif`; status bar runs `check --diff`; palette: deps, would-cycle, breakup, omit-edge, duplicates, ignore, explain (never starts a model review on save)
- Zed tasks and IntelliJ External Tools first versions under `editors/zed/` and `editors/intellij/`
- `repolens review --role-packs` / `--no-role-packs` overrides `[deep] role_packs` for an Audit
- `repolens plan` — estimate AI-pass size and time without calling the model (`--dry-run` still lists files only)
- `repolens journal` — last finished pass and chars in/out from `.repolens/journal.jsonl`
- `repolens diff-audit A B` — resolved vs new findings between two JSON reports
- `--git-diff` — AI pack limited to the git change-set (plus import neighbours); scanners and fast checks still cover the whole tree
- `--resume` / `--no-resume` — reuse or skip saved AI passes; Ctrl+C once keeps finished passes
- `--verify-findings` — Grounded vs Suspect on Critical/High; Suspect rows lower the gate score
- `--import-sarif` (repeatable) and `--require-sarif-import` — merge CodeQL/Sonar/ESLint-style reports; fail if a listed file is missing
- `--deep-passes` / `[deep] max_passes` — cap how many AI bands run (1 = security-only)
- `[deep] role_packs` — optional per-band file packs (architecture pass can use outlines); opt-in, default off
- Vertex and Bedrock providers (`repolens init --provider vertex|bedrock`)
- Fast checks: function complexity, test inventory, near-duplicates, scorecard
- Python import-cycle snapshot: `repolens baseline set` / `show`, `repolens check --diff`, `repolens review --ratchet`
- Editor/CI helpers (no AI): `repolens check --format sarif|jsonl`, `repolens graph …`, `repolens duplicates`, `repolens ignore add|list`
- `repolens learn adapt` — local skip patterns from feedback (`[deep] learned_prefs`, default off)
- Git history secret scan (values not copied into the report)
- Report provenance: version, dirty tree, scanner/tool hashes

### Changed

- Severity counts (Critical/High/Medium/Low) come from scanners and fast checks only; AI prose is “Model notes” and does not move the gate
- Checklist questions show answered / does not apply / not answered; low scores name the missed items
- Plan to fix is quick wins vs larger work (no hour estimates)
- `--git-diff` findings tagged new vs already in the tree
- Duplicate advisories from two tools merged once
- Local models share a turn-taking queue; cloud providers do not; silence after the first token stops after 5 minutes
- Default skip of generated trees (`bin/`, `gen/`, `target/`, …); scanners still walk the full tree
- `.gitignore` check requires common secret patterns (`.env`, keys, `credentials.json`, …)
- `--timeout` no longer kills a stream that is still producing tokens
- CI workflows: read-only defaults, Dependabot, pinned CodeQL
- Docs: [command atlas](./command-atlas.md), [compare.md](./compare.md)

### Fixed

- False “N/A — this does not exist” when the tree clearly has matching files
- Empty / invalid model output no longer counted as a real finding

## [0.1.0a1] — 2026-09-24


First public preview on the Python package site. You install **`repolens-audit`**; the command you type is still `repolens`.

```bash
pip install "repolens-audit[scanners]==0.1.0a1"
repolens version
```

### Changed (PyPI distribution name #1)

- Publish as **`repolens-audit`** on PyPI (`repolens` / `repo-lens` blocked by
  name similarity). Import package and console script remain `repolens`.

### Added (Phase 7 enterprise CI #3)

- Jenkins, CircleCI, and GitLab CI recipes in [ci.md](./ci.md); email / Slack-Teams
  summary webhooks; ephemeral adaptive-cache guidance; forge push-protection vs
  RepoLens audit; FAQ *Corporate CI/CD & delivery*

### Fixed (cross-source SCA dedupe #14)

- Dedupe key includes resolved ecosystem (lockfile / advisory family); only
  collapse scanner↔LLM pairs; preserve input order (Sourcery review on PR #23)
- Reject unknown↔unknown ecosystem matches when file paths differ (Sourcery on PR #24)

### Added (gate UX copy #17 MVP)

- CLI summary and Markdown reports: FAQ-aligned one-liner that gate confidence is
  review-package adequacy (not “% secure”); **Unique Critical/High** with raw
  count when #14 collapsed scanner/LLM rows (`#17b` local UI calibrations remain
  post–Phase 7)

### Added (cross-source SCA dedupe #14)

- Collapse scanner + LLM findings for the same advisory/package before gate
  severity penalties; prefer scanner severity (LLM cannot raise Critical);
  record `evidenceSources`, `rawCriticalHighCount`, and `rawTotalFindings`

### Changed (vacuous pass confidence #21)

- Deep mode: floor genuine vacuous LLM pass confidence (75/55) so clean
  checklist-complete packages are not stuck at gate 0%; clarify empty-pack
  confidence in prompts (#21)

### Added (Two-Lane presentation & CQ parity)

- **Two-Lane headline** in Markdown reports and CLI summary (`format_two_lane_headline`) — Fast/Slow Brain file counts, optional lane seconds, bypass wording
- Provenance: **`fastBrainSeconds`** / **`llmSeconds`** when measurable; metrics table rows for lane timings
- **Theme-family clustering** — collapse heuristic ↔ LLM twins (e.g. gitignore hygiene, mega-file / structure); severity wins; on ties prefer scanner → **llm** → heuristic
- Fast Brain **`heuristic.deep_nesting`** (indent-depth, line-based, no AST) → `arch.readability_complexity`
- Docs: fair dogfood recipe (`--ci` / adaptive, not `--full` for speed demos); positioning vs prompt-paste; no cross-tenant percentiles; scanners vs gitignore heuristics ([faq.md](./faq.md), [command-atlas.md](./command-atlas.md))

### Changed (explain credibility)

- `repolens explain`: phase lines + LLM heartbeats (`-v` / `-q` / `--heartbeat`)
- Mega-file / large files: feed **symbol outline** (AST) into the prompt; forbid generic `UI_module`-style splits
- Reject generic boilerplate LLM answers; render **moves**, **importDiff**, proposed refactor, structure evidence
- Clearer diagram note: optional PNG skip ≠ failure
- Explain prompt: **1–3 distinct** solutions (no filler clones); safe **additive** import diffs
- Post-process: dedupe identical `moves`; warn when diffs strip `typer`/stdlib; IDE-safe Mermaid (`---` edges); diagrams + next steps grounded in plan moves

### Added (finding-field glossary)

- FAQ: **What do finding fields mean?** — human labels **Fingerprint** / **Occurrence** (JSON still `stableId` / `runId`)
- Either UUID works with `repolens explain`; **prefer Fingerprint**
- Markdown reports: **Finding fields** primer + per-issue Fingerprint/Occurrence labels
- [command-atlas.md](./command-atlas.md): **Example** column + Fingerprint-first explain examples

### Added (Phase 6.11 Fast Brain / Two-Lane)

- **Fast Brain:** whole-tree (default 10k) parallel heuristics + packs; fingerprints on that set
- **Slow Brain:** LLM sample still `[general].max_files` (default 200); `--ci` triage can include heuristic High+ hits
- Provenance: `fastBrainFiles` / `llmPackFiles`; reject AST-heavy work in Fast Brain (regex/line/stat/hash only)
- Summary + Markdown Metrics show Fast Brain / LLM pack file counts (not just LLM-cap `max_files`)
- Inventory honesty: removed-from-tree vs dropped-from-pack; FAQ Two-Lane guidance

### Changed (inventory honesty)

- Progress shows Fast/Slow brain inventory caps; adaptive cache labels **removed from tree** vs **dropped from inventory pack**

### Added (Phase 6.10 optional domain packs)

- Pack registry (`repolens packs list`) with opt-in `[packs] enabled` / `--pack`
- **azure-sentinel** pack: SOAR/Logic Apps playbook + light heuristics (tenant/subscription IDs, connector secrets)
- Pack heuristics run on scanners-only / CI triage bypass; core `sentinel` unchanged when packs off
- [packs-quickcheck.md](./packs-quickcheck.md) — pack-only expected CLI output + timings
- [command-atlas.md](./command-atlas.md) — holy-grail CLI map (install → all commands → if/then → timings → troubleshooting)

### Added (Phase 6.9 best-effort reachability & verify)

- Scanner-owned SCA metadata on Issues (package / versions / advisory) from Trivy & OSV
- Deterministic **usage hints** (import/require/text match) — not reachability claims
- Near-duplicate finding clustering (keep highest severity)
- Opt-in `--verify-findings` / `[deep].verify_findings` for Critical location re-check (non-fatal)
- FAQ honesty: no proprietary reachability graphs

### Added (Phase 6.8 PR suggested-fix UX)

- `repolens pr-summary` — Critical/High suggested fixes for `$GITHUB_STEP_SUMMARY`
- GitHub Actions: `--annotate` emits `::error` / `::warning` (no PR review-comment API)
- Action inputs: `pr-summary`, `sarif`, `reports-dir` (defaults on for summary/SARIF)

### Added (Phase 6.7 suppressions & local feedback)

- `.repolens-ignore` (stableId or file+category, required reason, optional expiry)
- Inline `#` / `//` `repolens:disable-next-line` and disable/enable blocks (LLM/heuristic only)
- Suppressed findings excluded from `--fail-on` and SARIF; listed under **Suppressed** in Markdown
- `repolens feedback down|list` — local-only; writes ignore entries (no cloud upload)
- Optional Critical(/High) self-consistency: `[deep].critical_consistency = heuristic|llm`
- Feedback → soft calibrations: `feedback down` logs `.repolens/feedback.jsonl`; matching LLM/heuristic FPs demoted (scanners untouched)

### Added (Phase 6.6 public benchmark & credibility)

- Pre-registered methodology led by **remediation rate / MTTR / suggested-fix apply %** 
- MVP results table with honest TBD + dogfood latency/triage proxies 
- `repolens score-report` — supporting actionability metrics from FindingReport JSON (not remediation rate)

### Added (Phase 6 issue explain + diagrams)

- Hybrid issue IDs: `stableId` (UUID v5) + `runId` (UUID v4) on every finding; shown in Markdown reports
- `[explain]` config + `repolens explain <uuid>` + `review --explain uuid[,…]`
- Foolproof diagram spine: Mermaid validate → one repair → textual fallback; optional `mmdc` image never blocks exit 0
- `.repolens/last_report.json` pointer (and JSON sidecar when `--format md`) for explain lookup

### Added (Phase 6.1 Trivy + Checkov plugins)

- Optional `trivy` plugin (pinned 0.73.0 archives + SHA-256) — `trivy fs` vulns/misconfig → report Issues
- Optional `checkov` plugin (pip pin in cache venv) — IaC failed_checks → report Issues
- Scanner evidence block fed into deep / single-shot LLM prompts
- Opt-in via `[scanners].enabled` or `--scanners …,trivy,checkov` (defaults unchanged)

### Added (Phase 6.5 playbook depth & calibration)

- Security checklist names SSRF, path traversal/Zip Slip, XXE, NoSQL, ReDoS, log injection, weak PRNG, JWT pitfalls, rate limits, supply-chain integrity
- Evidence-first + optional CWE/OWASP tagging in playbook; architecture cites Trivy/Checkov for IaC
- FP calibrations: `test_fixture_secrets`, `intentional_vuln_example` (default on)
- Extended coverage themes for the new checklist items

### Added (Phase 6.4 anchored SARIF)

- `--sarif` writes SARIF 2.1 with Verification & Anchor (`anchorQuote` resolve)
- Scanner findings trusted by location; unverified LLM/heuristic rows omitted from SARIF and flagged in Markdown
- GHAS / artifact upload recipes in [ci.md](./ci.md)

### Added (Phase 6.3 CI triage routing)

- `--ci` / `[ci]` triage: LLM bypassed when scanners clean; hit-file pack otherwise
- Parallel scanner runs; Issue `source` tags; report `provenance` (version, git SHA, triage flags)
- `--fail-on` can gate on scanner findings only; Action `ci: true` by default
- Docs: enterprise PR recipe in [ci.md](./ci.md) / FAQ

### Added (Phase 6.2 SBOM / licenses / SCA)

- CycloneDX SBOM via Trivy when available (`sbom.cdx.json` beside the report)
- License IDs + notes in JSON `supplyChain` and Markdown **Supply chain**
- OSV ↔ Trivy CVE dedupe (prefer OSV); `[scanners] sbom` / `licenses` knobs (default on)
- LLM SCA guardrails: no invented dependency graphs or reachability from lockfiles (prompt + FAQ + security playbook)

### Added (Phase 6.x design — remaining slices)

- Roadmap for CI triage / anchored SARIF / suppressions before Phase 7 (design)
- Implementation plan for enterprise CI triage routing (maintainer-local; see design umbrella)
- Blog draft: enterprise scale vs full-LLM PR checks (blog)
- End-user [rules.md](./rules.md) + AppSec comparison note

### Added

- Standard **AI / LLM disclaimer** on every Markdown gate report; FAQ + README pointers (no liability for reliance on AI/tool-assisted output)

### Added (Phase 5.2 theme coverage & report breakdown)

- **Core + Extended** theme registry in `coverage.json` (`pack: core|extended|meta`)
- Report **Theme breakdown** (Markdown + JSON `themes[]`): Core on every deep review; Extended on `--full-audit`; sentinel = Core P1 only
- Heuristic → theme mapping (mega-file, siblings, gitignore/secrets, scripts/TODO, CI gaps)
- Coverage id aliases (`sec.secrets` → `sec.repo_hygiene_secrets`, `sec.deps_config` → `sec.deps_supply_chain`)
- FAQ: Core vs Extended themes; design doc updated

### Added (Phase 5.1 deep hardening)

- **Gate confidence** recalibrated from coverage (lazy N/A → missed); separate **security / architecture / reliability audit confidence**
- Report **Metrics** glossary (confidence ≠ “% secure”); CLI summary shows security audit %
- Mega-file heuristic skips docs / `xcuserdata` / `pbxproj` by default
- Priority band coercion (heuristics / non-`sec.*` off P1)
- Deep progress wait timer resets **per pass**
- Streamed LLM wait progress (Ollama + BYOK); report **Duration** + `{mode}_HHMM` filenames
- Sentinel / partial modes omit unscored audit bands (not `0%`)
- User docs: adaptive UX (FAQ / setup / try-on); Phase A same-`--deep`-pipeline tip complete

### Added (Deep coverage)

- Multi-pass **deep coverage** for LLM runs (default on): heuristics + chunked P1→P3 + checklist coverage tally; `--deep` / `--no-deep` (single-shot)
- **Rules registry** by id (project `.repolens/rules/` → user → packaged defaults)—not hard-coded author-machine Markdown paths
- Graceful structured LLM spine: ask → coerce → micro-repair → degrade; always write a report (exit 0) on schema failure
- Guided script deep Y/n (default Y for review / full-audit; probes CLI help for `--deep`)
- Docs: FAQ deep coverage; setup / try-on tips; Anthropic/OpenAI use the same `--deep` pipeline (Phase A)

### Added (Phase 4 CI & ecosystem)

- GitHub Action (`action.yml`) with `run=auto|dry-run|scanners-only|llm`
- Example workflow + [ci.md](./ci.md) (includes Bitbucket script)
- PyPI Trusted Publishing workflow + [publishing.md](./publishing.md)
- Opt-in local learning: `repolens learn build|status|clear`, FTS index, consent
- Optional extra `repolens[local-ml]`; docs [local-learning.md](./local-learning.md)
- Monorepo example + [review-confidence-log.md](./review-confidence-log.md)

### Added

- Guided review script: `scripts/repolens-guided.sh` / `scripts/repolens_guided.py`
- Review progress feedback: phase lines, `--verbose` detail, LLM wait heartbeats (`--heartbeat`), `--quiet`
- Configurable LLM timeout: `--timeout`, `timeout_seconds` in config, `REPOLENS_TIMEOUT` (Ollama default **900s**)
- Phase 5 adaptive review: unified `.repolens/repolens.sqlite`, fingerprint sync, smaller LLM packs on warm runs, recommended timeout, `--full`, `repolens adaptive status`

### Fixed

- Missing provider errors now probe for Ollama and print `repolens init --provider ollama` + config path
- Empty `--path ""` (e.g. unset `$TARGET`) errors clearly instead of silently reviewing `.`
- `repolens init --provider ollama` uses an **installed** Ollama model (e.g. `qwen2.5:7b`) instead of always defaulting to `llama3.1` (documented in setup / FAQ / try-on-your-repo)

### Changed (docs sync)

- README / FAQ / SECURITY / setup / ADR / issue templates updated for Phases 0–4 complete
- [try-on-your-repo.md](./try-on-your-repo.md): macOS / Linux / Windows + commands for local / GitHub / Bitbucket / HF / git URL (`[username]` placeholders; `jackfrost` only as example); trimmed redundant substitution examples / dogfood OS duplication (self-review hardening PR4)
- [remote-sources.md](./remote-sources.md): expanded per-forge command + auth tables
- [install-extras.md](./install-extras.md) + README/FAQ: `[dev]` / `[scanners]` / `[local-ml]` live in RepoLens `pyproject.toml` (not in reviewed projects); CI guard `tests/test_docs_extras.py`

### Security

- Plugin installs verify SHA-256 for gitleaks/OSV release assets
- Publish workflow pins `pypa/gh-action-pypi-publish` to commit SHA (v1.13.0)
- Action `git-repository` restricted to https GitHub/GitLab/Bitbucket URLs
- Semgrep config overridable via `REPOLENS_SEMGREP_CONFIG` (offline-friendly)
- Dual-review gate process documented in CONTRIBUTING. Full exports stay on the maintainer machine.

### Added (Phase 3 scanners)

- Optional scanners: gitleaks, Semgrep, OSV-Scanner (detect PATH / cache)
- `repolens plugins status|list|install` with consent download (`--yes` for CI)
- Review flags: `--scanners`, `--require-scanners`, `--scanners-only`
- Report section **Automated scanners** + JSON `scannerRuns`
- Optional extra `pip install -e ".[scanners]"` (Semgrep via pip)
- Guide: [scanners.md](./scanners.md)

### Added

- Initial open-source scaffolding: README, phases tracker, MIT license, contributing docs
- Security and architecture playbooks under `playbooks/`
- Guide for using playbooks without the CLI (`docs/using-playbooks.md`)
- GitHub issue/PR templates and placeholder CI workflow
- Docs reorganized: root keeps `README.md` + `LICENSE`; community docs under `docs/`
- [FAQ](./faq.md): target languages, CLI language, tools/plugins, modes
- CLI & report schema design (Phase 0 exit)
- ADR-01 analysis runtime architecture with Mermaid HLD/sequence/component diagrams
- ADR diagram legend (shared Mermaid colours and prefixes)
- AI keys, scanners, OWASP/CVE, local learning design + FAQ answers

### Changed

- Phase 0 marked complete; CLI implementation language locked to **Python 3.11+**
- FAQ expanded: BYOK vs Ollama, optional scanners, layered OWASP/CVE, opt-in local learning
- Plain-language decision summary for non-technical readers (FAQ + design §5)
- Step-by-step setup guide for cloud AI, local Ollama, and scanners-only ([setup-ai-and-scanners.md](./setup-ai-and-scanners.md))
- Docs and playbooks made vendor-neutral (no editor-specific agent branding)

### Security

- Project `.repolens.toml` cannot override `provider` / `base_url` / `api_key_env` unless `--trust-project-config`
- `api_key_env` allowlisted; symlinks skipped; `report_dir` must stay under project root
- Provider error bodies no longer echoed to the terminal

### Added (Phase 2 remotes)

- `--bitbucket WORKSPACE/REPO` and `--hf` (models/datasets/spaces)
- Auth via `BITBUCKET_TOKEN` / `HF_TOKEN` (anonymous-first)

### Added (Phase 2 MVP)

- `--git-url` and `--github OWNER/REPO` with shallow clone, `--ref`, and temp cleanup
- GitHub auth: `GITHUB_TOKEN` / `GH_TOKEN`, else `gh auth token`
- Remote reports default to `./reports` under the current working directory
- Guide: [remote-sources.md](./remote-sources.md)

### Added (Phase 1 alpha)

- Python package `repolens` (`0.1.0a1`): `review`, `sentinel`, `architecture`, `export`, `init`, `version`
- Finding schema with mandatory Critical/High `impact` + `codeExample`
- OpenAI-compatible / Anthropic / Ollama adapters (BYOK; no embedded keys)
- Markdown + JSON report writers; pytest CI job

### Notes

- Published PyPI install is not tagged yet—install from source. See [phases.md](./phases.md)

## [0.0.0] - 2026-08-04

### Added

- Project bootstrap (pre-release documentation phase)
