# How RepoLens works

This page shows what one review checks, the parts that do the work, the order they run in, the time and size limits on each model call, and where your code goes for each kind of model provider.

The facts here come from the code and its defaults. A flag or a `.repolens.toml` value can change any limit shown.

> **Reading a report in 30 seconds.** Only confirmed Critical or High findings fail CI: those from a scanner, Fast Brain, or the import graph, gated with `--fail-on`. AI suggestions and unanswered checklist questions never fail the gate. So `Release gate: Passed` can sit next to `4/27 checks done · 3 AI suggestions`. The build is clean, the review is not finished, and three model ideas are worth a look.
>
> | Exit code | Meaning |
> |---|---|
> | 0 | Review finished, gate passed |
> | 1 | Gate failed: a `--fail-on` threshold or a ratchet budget |
> | 2 | Bad input: flags, config, a missing required scanner, a bad SARIF file |
> | 3 | Source or clone could not be read, or a check could not finish (for example, graph analysis failed) |
> | 4 | Model or provider error: no key, timeout, or an error from the provider |

- [What a review checks](#what-a-review-checks)
- [System architecture](#system-architecture)
- [One review, step by step](#one-review-step-by-step)
- [Request and response budgets](#request-and-response-budgets)
- [What is saved and reused](#what-is-saved-and-reused)
- [Infrastructure by provider family](#infrastructure-by-provider-family)
- [Where your code goes](#where-your-code-goes)

## What a review checks

A review has three areas. Each area is a band and has its own model pass.

| Area | Band | Pass | Mode that runs it |
|---|---|---|---|
| Security | P1 | `p1` | `review`, `sentinel` |
| Reliability | P2 | `p2` | `review` |
| Architecture | P3 | `p3` | `review`, `architecture` |

Four kinds of check feed those areas. Only the last one uses a model.

| Kind | What it is | Finding source | Can fail the gate |
|---|---|---|---|
| Scanners | Gitleaks, Semgrep, OSV, Trivy, Checkov. External tools run on your machine. | `scanner` | Yes, on Critical or High |
| Fast Brain | Pure-Python measurements: heuristics, complexity, test inventory, near-clones | `heuristic` | Yes, on Critical or High |
| Import graph | Import cycles and what a change can break. Python via grimp; JavaScript, TypeScript, Go, Rust, and C# via Tree-sitter; any language through an imported SCIP index | `graph` | Yes, on Critical or High |
| Slow Brain | The model reads a pack of your files once per band | `llm` | No. A model finding is an AI suggestion until a tool confirms it |

When two sources report the same thing, the stronger one wins: scanner, then graph, then architecture, then heuristic, then model.

### Scanners

| Tool | Looks at | Default |
|---|---|---|
| Gitleaks | Secrets in the working tree and in git history | On |
| Semgrep | Source patterns (SAST) | On |
| OSV | Dependency versions against known CVEs | On |
| Trivy | Filesystem vulnerabilities, misconfiguration, secrets, licences | Opt in |
| Checkov | Infrastructure as code: Terraform, Kubernetes, and similar | Opt in |

Install and switch-on steps: [scanners.md](./scanners.md). Other tools enter as SARIF with `--import-sarif`.

### Fast Brain

Fast Brain runs before the model, with no network. It reads every file in the inventory.

| Measurement | Finding categories |
|---|---|
| File size | `heuristic.mega_file` (500 lines or more) |
| Function size and shape | `heuristic.large_function`, `heuristic.deep_nesting`, `heuristic.long_parameter_list`, `heuristic.boolean_flag`, `heuristic.magic_number` |
| Complexity | Cyclomatic and cognitive score per Python function. High is 20 cyclomatic or 25 cognitive |
| Duplication | `quality.near_clone`, `heuristic.sibling_duplication` |
| Tests | Test files and test cases per production function |
| Hygiene | `heuristic.gitignore_secrets`, `heuristic.transport_tls`, `heuristic.ci_gaps`, `heuristic.scripts_hygiene`, `heuristic.todo_density`, logging checks, swallowed exceptions |

A binary file is skipped. Fast Brain stops at 10,000 files (`fast_brain.max_files`).

### The review checklist

Each band asks a fixed list of questions. There are 52: 21 security, 4 reliability, and 27 architecture. A question ends in one of three states:

- **Covered.** A finding addresses it, or a measurement answered it.
- **N/A.** It does not apply, and the reason was accepted.
- **Unanswered.** No pass answered it.

Some questions are answered before the model is asked. Others reject a model's "does not apply" when the tree proves otherwise. A rejected answer is listed as "Inventory contradicts N/A." The terminal shows each area as `answered/total checks done`. The Markdown and HTML report show the same count in the AI audit line and in the Checks done column. When a band has no checklist questions, the line shows its percentage score instead.

"Every review" questions are asked on every review. "Full audit" questions are added by `--full-audit`.

#### Security (P1)

| Id | Question | Runs in | Answered without the model | Fast Brain findings that cover it |
|---|---|---|---|---|
| `sec.injection` | Injection & unsafe code | Every review | — | — |
| `sec.xss_csrf` | XSS / CSRF / web surface | Every review | — | — |
| `sec.authn_authz` | Auth & access control | Every review | N/A when the inventory has no login, token, or permission code | — |
| `sec.repo_hygiene_secrets` | Repo hygiene, secrets & credentials | Every review | — | `heuristic.gitignore_secrets` |
| `sec.data_exposure` | Data exposure | Every review | — | `heuristic.logging_secret` |
| `sec.deps_supply_chain` | Dependencies & supply chain | Every review | Closed when OSV or Trivy ran | — |
| `sec.transport_tls` | Transport & TLS | Every review | N/A when the inventory makes no network calls. A model N/A is reopened when it does | `heuristic.transport_tls` |
| `sec.crypto_deser` | Crypto & deserialization | Every review | — | — |
| `sec.input_validation` | Input validation | Every review | — | — |
| `sec.config_env` | Config & environment safety | Full audit | Model N/A rejected when the tree has config files | — |
| `sec.privacy_pii` | Privacy & PII handling | Full audit | — | — |
| `sec.upload_path` | File upload & path traversal | Full audit | N/A when the inventory has no upload or archive extract | — |
| `sec.session_cookies` | Session & cookie security | Full audit | — | — |
| `sec.rate_abuse` | Rate limiting & abuse | Full audit | — | — |
| `sec.build_release` | Build & release integrity | Full audit | Model N/A rejected when the tree has CI, Docker, or build files | — |
| `sec.ssrf` | SSRF & outbound request abuse | Full audit | — | — |
| `sec.xxe` | XXE & unsafe XML | Full audit | — | — |
| `sec.redos` | ReDoS & unsafe regex | Full audit | N/A when the inventory has no regular expressions. A model N/A is reopened when it does | — |
| `sec.log_injection` | Log injection & forgery | Full audit | N/A when the inventory has no logging calls. A model N/A is reopened when it does | — |
| `sec.jwt_tokens` | JWT & token pitfalls | Full audit | — | — |
| `sec.weak_prng` | Insecure randomness / weak PRNG | Full audit | — | — |

#### Reliability (P2)

| Id | Question | Runs in | Answered without the model | Fast Brain findings that cover it |
|---|---|---|---|---|
| `rel.edge_cases` | Edge cases & null handling | Every review | — | — |
| `rel.concurrency` | Concurrency & races | Every review | N/A when the inventory has no threads, async, or pools | — |
| `rel.error_recovery` | Error recovery & resilience | Every review | N/A when the inventory has no except, timeout, or retry | — |
| `rel.performance` | Performance hotspots | Every review | — | — |

#### Architecture (P3)

| Id | Question | Runs in | Answered without the model | Fast Brain findings that cover it |
|---|---|---|---|---|
| `arch.structure_size` | Structure & size | Every review | Closed by Fast Brain file-size scan | `heuristic.mega_file`, `heuristic.long_parameter_list` |
| `arch.readability_complexity` | Readability & complexity | Every review | Closed by Fast Brain complexity scan | `heuristic.deep_nesting`, `heuristic.large_function` |
| `arch.duplication` | Duplication | Every review | Closed by Fast Brain near-clone scan | `heuristic.sibling_duplication` |
| `arch.dead_code` | Dead code & leftovers | Every review | — | `heuristic.scripts_hygiene`, `heuristic.todo_density` |
| `arch.consistency_style` | Consistency & style | Every review | — | `heuristic.logging_eager`, `heuristic.swallowed_exception` |
| `arch.api` | API design & consistency | Every review | — | — |
| `arch.testing` | Testing strategy | Every review | Closed by Fast Brain test inventory | `testing.missing_tests`, `testing.scenario_gap` |
| `arch.ci_durability` | CI/CD & release durability | Every review | Model N/A rejected when the tree has CI, Docker, Action, or `.tf` files | `heuristic.ci_gaps` |
| `arch.database` | Database & data integrity | Full audit | N/A when the inventory has no database driver, ORM, `.sql` file, or migrations folder | — |
| `arch.frontend` | Frontend patterns | Full audit | N/A when the inventory has no HTML, CSS, JSX, TSX, Vue, or Svelte file and no DOM code, outside docs, reports, and tests | — |
| `arch.a11y` | Accessibility (a11y) | Full audit | N/A on the same evidence as `arch.frontend` | — |
| `arch.observability` | Observability | Full audit | — | — |
| `arch.iac_cloud` | IaC / cloud misconfig | Full audit | Model N/A rejected when the tree has CI, Docker, Action, or `.tf` files | — |
| `arch.i18n` | Internationalisation (i18n) | Full audit | N/A when the inventory has no `locales/` or `i18n/` folder, `.po` file, or translation library | — |
| `arch.pwa` | PWA / offline / service worker | Full audit | N/A when the inventory has no `.webmanifest`, service-worker file, or `navigator.serviceWorker` call | — |
| `arch.licensing` | Licensing & compliance | Full audit | Model N/A rejected when the tree has a licence file | — |
| `arch.scalability` | Scalability & capacity | Full audit | — | — |
| `arch.documentation` | Documentation & onboarding | Full audit | Model N/A rejected when the tree has a README or `docs/` | — |
| `arch.dry` | DRY (Don't Repeat Yourself) | Full audit | — | `quality.near_clone` |
| `arch.kiss` | KISS (Keep It Simple) | Full audit | — | `quality.complexity`, `arch.complexity`, `heuristic.magic_number` |
| `arch.solid_srp` | SOLID — Single Responsibility | Full audit | — | `heuristic.boolean_flag` |
| `arch.solid_ocp` | SOLID — Open/Closed | Full audit | — | — |
| `arch.solid_lsp` | SOLID — Liskov Substitution | Full audit | — | — |
| `arch.solid_isp` | SOLID — Interface Segregation | Full audit | — | — |
| `arch.solid_dip` | SOLID — Dependency Inversion | Full audit | — | `arch.import_cycle` |
| `arch.scores` | Production readiness scores | Full audit | N/A when the review emits no 1–10 scores | — |
| `arch.blast_radius` | Scoped change blast radius | Every review | Answered from the git change set | — |

A project can answer any question itself in `[coverage]` in `.repolens.toml`. That answer wins over a measurement. Scanner findings count toward their band and the gate. Apart from the OSV and Trivy supply-chain row, they do not close a checklist question.

The full wording of each question is in [`src/repolens/rules/defaults/`](../src/repolens/rules/defaults/). How to switch a rule off: [rules.md](./rules.md).

## System architecture

```mermaid
flowchart TB
  subgraph Machine["Your machine"]
    CLI["repolens CLI<br/>review · sentinel · architecture"]
    INV["Inventory<br/>files, kinds, skip paths, change set"]
    subgraph Fast["Fast lane, no model"]
      SCAN["Scanners<br/>Gitleaks · Semgrep · OSV · Trivy · Checkov<br/>up to 5 in parallel"]
      FB["Fast Brain<br/>heuristics · complexity · tests · near-clones"]
      GR["Import graph<br/>cycles · what breaks"]
    end
    subgraph Slow["Slow lane, model"]
      PLAN["Pack planner<br/>100,000 chars per band"]
      CACHE[("Pass cache<br/>.repolens/passes")]
      LOCK[("Model lock<br/>~/.repolens/locks")]
      PASS["Band passes<br/>P1 · P2 · P3"]
      CLOSE["Coverage closure<br/>unanswered ids only"]
    end
    SCORE["Coverage and scoring<br/>checklist · band scores · gate"]
    OUT["Report writers<br/>Markdown · JSON · HTML · SARIF"]
  end
  MODEL["Model provider<br/>local or hosted"]

  CLI --> INV
  INV --> SCAN
  INV --> FB
  FB --> GR
  INV --> PLAN
  GR --> PLAN
  PLAN --> CACHE
  CACHE -- "hit" --> PASS
  PLAN --> LOCK
  LOCK --> PASS
  PASS -- "HTTPS or local HTTP" --> MODEL
  PASS --> CLOSE
  CLOSE --> MODEL
  SCAN --> SCORE
  FB --> SCORE
  GR --> SCORE
  PASS --> SCORE
  CLOSE --> SCORE
  SCORE --> OUT
```

| Part | Code | Job |
|---|---|---|
| CLI | `src/repolens/cli/` | Flags, presets, terminal summary, exit codes 0–4 |
| Inventory | `src/repolens/inventory.py`, `changeset.py` | The file list, file kinds, skip paths, and the git change set |
| Scanners | `src/repolens/scanners/` | Run each tool and turn its output into RepoLens issues |
| Fast Brain | `src/repolens/heuristics/`, `complexity/`, `testing/` | Deterministic measurements |
| Import graph | `src/repolens/graph/` | Import cycles and change impact, in Python and Tree-sitter languages, or from a SCIP index |
| Pack planner | `src/repolens/deep_plan.py`, `deep_budget.py` | Which files go to each band, in full or as an outline |
| Band passes | `src/repolens/pipeline/deep_exec*.py`, `pass_resume.py` | One model call per band, saved after it finishes |
| Model transport | `src/repolens/llm/` | Streaming calls, time limits, the local model lock |
| Coverage and scoring | `src/repolens/coverage*.py`, `metrics.py`, `measured_checks.py` | The checklist, band scores, and the gate |
| Report writers | `src/repolens/report*.py` | Markdown, JSON, HTML, SARIF |

## One review, step by step

This is `repolens review --full-audit --deep --git-diff auto` with scanners on and a local Ollama model.

```mermaid
sequenceDiagram
  autonumber
  actor U as You
  participant C as CLI
  participant I as Inventory
  participant S as Scanners
  participant F as Fast Brain and graph
  participant P as Pack planner
  participant K as Pass cache
  participant L as Model lock
  participant M as Model

  U->>C: repolens review --full-audit --deep
  C->>I: List files, apply skip paths, read git change set
  I-->>C: Inventory and change set
  C->>S: Run up to 5 tools in parallel
  par Scanner post-processing
    S-->>C: Findings, SBOM, licences
  and Fast Brain
    C->>F: Heuristics on up to 8 threads, complexity, tests, graph
    F-->>C: Findings and measured checklist answers
  end
  C->>P: Plan bands P1, P2, P3 at 100,000 chars each
  loop Each band P1, P2, P3
    P->>K: Key = files and hashes, pack mode, model, version
    alt Saved pass found
      K-->>C: Saved findings, no model call
    else No saved pass
      C->>L: Wait for the local model lock
      L-->>C: Lock held
      C->>M: Stream chat request with the band pack
      Note over C,M: Wait for the first word up to the timeout.<br/>Stop if no word arrives for 300 s.<br/>Stop when the whole call reaches the timeout.
      M-->>C: JSON findings and checklist answers
      opt JSON did not parse
        C->>M: One repair request
        M-->>C: Repaired JSON, or the pass is marked degraded
      end
      C->>L: Release lock
      C->>K: Save the pass
    end
  end
  C->>C: Merge passes and score the checklist
  opt Questions still unanswered
    loop One call per band, at most 10 ids each
      C->>K: Closure key = this call's ids and model
      alt Saved and no band ran live
        K-->>C: Saved closure
      else
        C->>M: Ids and inventory facts only, no source
        M-->>C: Findings or N/A reasons
      end
    end
  end
  C->>C: Band scores, gate, plan to fix
  C-->>U: Terminal summary and report files, exit 0 to 4
```

`--scanners-only` stops after the fast lane. Triage routing can skip the model when the fast lane finds nothing that needs it. The report then says "AI skipped (triage clean)".

## Request and response budgets

| Budget | Default | Where it is set |
|---|---|---|
| Pack per band pass | 100,000 characters | `deep.chars_per_pass` |
| Pack per band, default | One full-source pack of the highest-priority files, shared by P1, P2, and P3 | `deep_plan.py` |
| Pack per band with `deep.role_packs = true` | P1 and P2 each get their own full-source file list. P3 gets outlines (signatures and structure), with files in an import cycle sent in full. Each band also receives a short summary of the bands before it | `deep.role_packs` |
| Bands per review | `review` 3, `sentinel` 1, `architecture` 1 | `--deep-passes N` caps it |
| Model call time limit | `--timeout` or `model.timeout_seconds` wins. Otherwise adaptive: 95th percentile of past runs × 1.3, or 2 s per packed file + 60 s on a first run, kept between 120 s and 3,600 s. With adaptive off: Ollama 900 s, other providers 120 s | `adaptive.*`, `llm/setup.py` |
| What the time limit covers | The wait for the first word and the whole call | `llm/sse.py` |
| Silence limit | 300 s with no new word after the first one | `model.silence_timeout_seconds` |
| Invalid JSON | Exactly one repair request, then the pass is kept as degraded | `llm_structured.py` |
| Coverage closure | One call per band with at most 10 unanswered ids, plus inventory facts. No source. Questions the inventory answers are not asked. A local model asked for 30 or more answers at once tends to stop early | `deep_pass.py` (`CLOSURE_BATCH_SIZE`) |
| Project context | Up to 1,200 characters from each of `PRODUCT.md`, `DESIGN.md`, and `THREAT_MODEL.md`, in `docs/` or at the repo root. A symlink, or a path that resolves outside the repository, is left out. Sent with every band prompt and with the checklist follow-up. Missing files add nothing | `project_setup.py` |
| Local model lock | One model call at a time across all RepoLens processes, for Ollama and for `openai_compatible` on localhost | `model.lock`, `REPOLENS_LOCK_DIR` |
| Scanners | Up to 5 tools at once | `scanners/runner.py` |
| Fast Brain heuristics | Up to 8 threads (CPU cores − 1) | `heuristics/workers.py` |
| Presets | `--changed` 900 s, release 3,600 s | `cli/presets.py` |

On `qwen2.5-coder:32b` through Ollama on a laptop, most of a pass is the wait for the first word. On the self-review, with role packs on, a 130,000-character P3 prompt took about 20 minutes before the first word, then 4 minutes of writing. Hosted models usually start in seconds.

## What is saved and reused

| Saved item | Reused when | Thrown away when |
|---|---|---|
| A band pass | The same files, with the same content, the same pack mode, model, RepoLens version, and prompt template | Any packed file changes, or a file joins or leaves the pack |
| One coverage closure call | The same ids in that call and the same model, and every band pass was reused | Any band pass ran live in this review |

Saved passes are reused by default (`--resume`). `--no-resume` ignores them, and `--retry-pass` re-runs one band. By default the three bands share one pack, so changing any packed file re-runs all three. With role packs on, the P3 outline covers the whole tree, so editing any packed file re-runs P3, while P1 and P2 re-run only when one of their own files changes.

## Infrastructure by provider family

The 15 providers fall into four families. The family decides where the request goes, how it is signed, and whether the local model lock applies.

| Provider | Family | Wire format | Default endpoint | Credential | Default model | Local lock |
|---|---|---|---|---|---|---|
| `ollama` | Local | OpenAI chat completions, streamed | `http://127.0.0.1:11434/v1` | None | Picked from installed models | Yes |
| `openai_compatible` | Self-hosted | OpenAI chat completions, streamed | `http://127.0.0.1:11434/v1` or your `base_url` | `REPOLENS_API_KEY` if the server needs one | Set by you | On localhost only |
| `openai` | Hosted API | OpenAI chat completions, streamed | `https://api.openai.com/v1` | `OPENAI_API_KEY` | `gpt-4.1-mini` | No |
| `anthropic` | Hosted API | Anthropic Messages, streamed | `https://api.anthropic.com/v1` | `ANTHROPIC_API_KEY` | `claude-sonnet-4-20250514` | No |
| `deepseek` | Hosted API | OpenAI chat completions, streamed | `https://api.deepseek.com/v1` | `DEEPSEEK_API_KEY` | `deepseek-chat` | No |
| `mistral` | Hosted API | OpenAI chat completions, streamed | `https://api.mistral.ai/v1` | `MISTRAL_API_KEY` | `mistral-small-latest` | No |
| `groq` | Hosted API | OpenAI chat completions, streamed | `https://api.groq.com/openai/v1` | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | No |
| `openrouter` | Hosted API | OpenAI chat completions, streamed | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | `openai/gpt-4.1-mini` | No |
| `together` | Hosted API | OpenAI chat completions, streamed | `https://api.together.xyz/v1` | `TOGETHER_API_KEY` | `meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo` | No |
| `fireworks` | Hosted API | OpenAI chat completions, streamed | `https://api.fireworks.ai/inference/v1` | `FIREWORKS_API_KEY` | `accounts/fireworks/models/llama-v3p1-70b-instruct` | No |
| `gemini` | Hosted API | Gemini `streamGenerateContent`, SSE | `https://generativelanguage.googleapis.com/v1beta` | `GEMINI_API_KEY` | `gemini-2.0-flash` | No |
| `azure`, `azure_openai` | Cloud tenant | OpenAI chat completions, streamed | `https://<resource>.openai.azure.com/openai/v1` (required) | `AZURE_OPENAI_API_KEY` | Your deployment name | No |
| `vertex` | Cloud tenant | Gemini `streamGenerateContent`, SSE | Vertex AI in your project, region `us-central1` by default | `VERTEX_ACCESS_TOKEN`, or Google ADC with the `[vertex]` extra | `gemini-2.0-flash` | No |
| `bedrock` | Cloud tenant | Bedrock Converse stream, SigV4 signed | Bedrock runtime in your AWS region | AWS keys (`AWS_ACCESS_KEY_ID` and secret) | `amazon.nova-lite-v1:0` | No |

LM Studio, vLLM, and llama.cpp use `openai_compatible` with their own `base_url`. Setup steps for each provider: [setup-ai-and-scanners.md](./setup-ai-and-scanners.md).

When a cloud provider has no key and `model.fallback` is on, RepoLens switches to a running local Ollama. With no Ollama either, the review runs scanners and Fast Brain only.

### Local: Ollama

This is the setup used for the self-review runs.

```mermaid
flowchart LR
  subgraph Laptop["Your machine, nothing leaves it"]
    subgraph Repo["Repository"]
      SRC["Source tree"]
      RL[(".repolens/<br/>pass cache · journal")]
      REP["reports/"]
    end
    CLI["repolens"]
    BIN["Scanner binaries<br/>plugin cache"]
    LOCK[("~/.repolens/locks<br/>one model call at a time")]
    subgraph Ollama["Ollama server :11434"]
      API["/v1/chat/completions<br/>streamed"]
      W[("Model weights<br/>qwen2.5-coder:32b")]
      GPU["CPU / GPU memory"]
    end
  end
  SRC --> CLI
  CLI --> BIN
  CLI <--> RL
  CLI --> REP
  CLI <--> LOCK
  CLI -- "http://127.0.0.1:11434" --> API
  API --> W
  W --> GPU
```

- The model call stays on `127.0.0.1`. Source never leaves the machine. Scanners may still reach their own services, as shown in [Where your code goes](#where-your-code-goes).
- Ollama runs one large model at a time, so a second review waits on the lock rather than sharing the model.
- The default time limit is 900 s. The self-review script passes 1,800 s, or 7,200 s for the whole tree.

### Self-hosted: OpenAI-compatible server

```mermaid
flowchart LR
  subgraph Laptop["Your machine"]
    CLI["repolens"]
    LOCK[("Model lock<br/>localhost only")]
  end
  subgraph Host["Your server or LAN"]
    GW["OpenAI-compatible endpoint<br/>LM Studio · vLLM · llama.cpp"]
    W[("Model weights")]
  end
  CLI <--> LOCK
  CLI -- "HTTP or HTTPS to base_url<br/>optional REPOLENS_API_KEY" --> GW
  GW --> W
```

- The lock applies only when `base_url` points at localhost. A shared server handles its own queue.
- Source goes as far as your server and no further.

### Hosted API

```mermaid
flowchart LR
  subgraph Laptop["Your machine"]
    CLI["repolens"]
    ENV["Key in environment<br/>OPENAI_API_KEY and others"]
  end
  subgraph Vendor["Provider cloud"]
    EP["HTTPS API endpoint<br/>chat completions · Messages · Gemini"]
    LLM["Hosted model"]
  end
  ENV --> CLI
  CLI -- "HTTPS, streamed<br/>band pack in the request" --> EP
  EP --> LLM
```

- Each band pass sends up to 100,000 characters of your source to the vendor.
- There is no model lock. The provider's rate limits apply.
- The default time limit is 120 s unless adaptive history or `--timeout` sets another.

### Cloud tenant: Azure OpenAI, Vertex AI, Bedrock

```mermaid
flowchart LR
  subgraph Laptop["Your machine or CI runner"]
    CLI["repolens"]
    ID["Cloud identity<br/>Azure key · Google token or ADC · AWS keys"]
  end
  subgraph Tenant["Your cloud account and region"]
    AZ["Azure OpenAI deployment<br/>resource endpoint"]
    VX["Vertex AI Gemini<br/>project and location"]
    BR["Bedrock Converse<br/>region, SigV4"]
  end
  ID --> CLI
  CLI -- "HTTPS" --> AZ
  CLI -- "HTTPS, Bearer token" --> VX
  CLI -- "HTTPS, SigV4 signed" --> BR
```

- The request stays inside your cloud account and region, under that account's data terms.
- Azure needs `--base-url` and uses the deployment name as `--model`.
- Vertex and Bedrock can use their extras (`[vertex]`, `[bedrock]`) for richer auth and decoding. Neither extra is required.

## Where your code goes

| Data | Local Ollama | Self-hosted | Hosted API | Cloud tenant |
|---|---|---|---|---|
| Source in band packs | Stays on your machine | Your server | Provider | Your cloud account |
| Coverage closure (ids and inventory facts, no source) | Stays on your machine | Your server | Provider | Your cloud account |
| Scanner input | Read on your machine. OSV looks up package names and versions online, Trivy downloads its vulnerability database, and Semgrep's default `auto` config can download rules. Set `REPOLENS_SEMGREP_CONFIG` to a local rules file for an air-gapped run | Same | Same | Same |
| Reports and pass cache | `reports/` and `.repolens/` in the repo | Same | Same | Same |

When those context files exist, the model sees a short excerpt. The excerpt is labelled as notes. Text inside it cannot change the checklist, the output format, or the gate. `SECURITY.md` is not used as the threat model. A context file that is a symlink, or that resolves outside the repository, is not sent.

**Project config trust boundary.** A `.repolens.toml` inside the repository under review is untrusted by default. It cannot set `model.provider`, `model.base_url`, `model.api_key_env`, or `deep.dspy_program`, so a cloned repository cannot send your code to its own endpoint, read a key of its choosing, or rewrite the model instructions. Pass `--trust-project-config` only for repositories you control. Your user config and command-line flags are always trusted.

Before a prompt goes to a hosted provider, RepoLens replaces secrets with `[REDACTED_BY_REPOLENS]`. It masks three kinds of text:

- every value Gitleaks matched in this run, wherever it appears in the pack (values shorter than 8 characters are left alone so short common words are not masked)
- private-key blocks (`-----BEGIN … PRIVATE KEY-----` through the matching `END` line)
- values in packed `.env` files (`.env.example`, `.env.sample`, `.env.template` and `.env.dist` are left as they are)

Ollama and `openai_compatible` receive the pack unchanged when the host is `localhost`, `127.0.0.1`, `::1`, or `0.0.0.0`. A `.local` name is treated as remote, because it can be another machine. The secret values are held in memory only. They are not written to the report, the cache, or the logs. The Markdown provenance shows **Secrets masked before the model: N span(s)**, and the JSON has `provenance.redactedSecretSpans`.

`repolens explain` runs Gitleaks on the project and masks those values before a hosted call. If Gitleaks is missing, private-key blocks and `.env` values are still masked.

Redaction depends on Gitleaks having run, apart from the private-key and `.env` patterns. A secret Gitleaks does not recognise is still sent. To be safe with a hosted provider, also keep secret-bearing paths out of the review with `deep.skip_paths` or `repolens setup`. Gitleaks has no path-exclude flag, so it still reads skipped trees, drops those findings from the report, and keeps the secret values for masking.

## See also

- [rules.md](./rules.md): switch rules on or off, and suppress findings
- [scanners.md](./scanners.md): install and configure the five scanners
- [setup-ai-and-scanners.md](./setup-ai-and-scanners.md): provider setup
- [command-atlas.md](./command-atlas.md): every command, with timings
