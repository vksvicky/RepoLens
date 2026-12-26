# Setup guide: three ways to run reviews

**Audience:** anyone setting up RepoLens for the first time.  
**Related:** [FAQ (plain English)](./faq.md#decisions-in-plain-english-start-here) · Why these options exist

## Three paths

| Path | Role | Typical deep-audit wall clock |
|------|------|-------------------------------|
| **[A. Cloud BYOK](#option-a--cloud-ai-your-own-api-key)** (Bedrock / Vertex / Gemini / Anthropic / OpenAI…) | A key you bring. The prompt stays in your cloud account. RepoLens does not host the model. | Often **tens of minutes** for a mid-size repo (not “5 minutes” for every tree) |
| **[B. Local Ollama](#option-b--local-ai-on-your-computer-e-g-ollama)** | The model stays on this machine. Hardware-dependent; 14B–32B+ models. | Often **1–3+ hours** (or out of memory) on thin laptops |
| **[C. Scanners only](#option-c--checklist-scanners-only-no-ai-narrative)** | Secrets and known-bug lists, with no written explanation. | **Seconds–minutes** (no model) |

A full local 32B review takes the time in that table. Which model to run day to day is written here after the local-versus-BYOK benchmark, in [benchmark.md](./benchmark.md). Until those rows exist, pick the path that matches where the code is allowed to go. Order-of-magnitude table: [FAQ — runtime estimates by provider class](./faq.md#runtime-estimates-by-provider-class) · [command atlas](./command-atlas.md#7-how-long-does-a-review-take).

RepoLens itself is the **review process**. Pick **one** path (you can combine A or B with C later):

| Option | Best when… | Full written report? |
|--------|------------|----------------------|
| **[A. Cloud BYOK](#option-a--cloud-ai-your-own-api-key)** | Excerpts may go to your cloud account | Yes |
| **[B. Local Ollama](#option-b--local-ai-on-your-computer-e-g-ollama)** | Air-gap; code must never leave the machine | Yes (if hardware fits) |
| **[C. Scanners only](#option-c--checklist-scanners-only-no-ai-narrative)** | PR gates / inventory without AI narrative | No — inventory only |

> **Status today:** Phases **0–9** complete — `pip install "repolens-audit[scanners]==1.3.1"` or from source (`pip install -e .`) then `repolens init`. For skip paths in the project under review, run `repolens setup --path /path/to/your/project`.  
> - Options **A** and **B** work via the CLI **or** **[playbooks + any LLM chat](./using-playbooks.md)**.  
> - Option **C** scanners: `repolens plugins install` · [scanners.md](./scanners.md).  
> - CI: [ci.md](./ci.md) · Local learning: [local-learning.md](./local-learning.md).  
> - Test on any local folder: [try-on-your-repo.md](./try-on-your-repo.md).  
> - Full command atlas: [command-atlas.md](./command-atlas.md).

---

## Before any option

1. Install **[Git](https://git-scm.com/downloads)** if you do not have it.  
2. Have the **project folder** on your computer, **or** use a remote (`--github` / `--git-url` — see [remote-sources.md](./remote-sources.md)).  
3. After `pip install`, run `repolens init --provider ollama` (or a cloud provider, or `none`), then `repolens setup --path /path/to/your/project`, then `repolens review --path /path/to/your/project`. Skip `init` for `--scanners-only`.  
4. Decide how private the code is:
   - OK to send excerpts to **your** approved cloud AI (BYOK) → **Option A**.  
   - Must stay on this machine → Option B (air-gap; skip cloud keys; budget hours + RAM).

---

## Option A — Cloud AI (your own API key)

### What you are doing
You create an account with an AI company (or use Bedrock / Vertex in your cloud), copy a **secret key**, and let RepoLens use that key to read code excerpts and write the report. RepoLens never hosts the model — **bring your own key (BYOK)**.

### Steps

#### 1) Create a key with a provider

**First-class BYOK** (named in `repolens init --provider …`):

| Provider | Env var | Where to get a key (typical) | Progress while waiting |
|----------|---------|------------------------------|------------------------|
| `openai` | `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com) → API keys | Streamed chars/chunks |
| `anthropic` | `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) → API keys | Streamed chars/chunks (Messages SSE) |
| `deepseek` | `DEEPSEEK_API_KEY` | [platform.deepseek.com](https://platform.deepseek.com) → API keys | Streamed chars/chunks |
| `gemini` | `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) | Streamed chars/chunks (native Generative Language SSE) |
| `vertex` | `VERTEX_ACCESS_TOKEN` (or ADC via `[vertex]` extra) | GCP project + Vertex Gemini | Streamed SSE (same shape as Gemini); set `VERTEX_PROJECT` |
| `bedrock` | `AWS_ACCESS_KEY_ID` (+ secret / region) | AWS Bedrock Converse | Streamed event-stream text deltas |

```bash
repolens init --provider gemini --force
export GEMINI_API_KEY=...

repolens init --provider vertex --force
export VERTEX_PROJECT=my-gcp-project
export VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token)
# or: pip install 'repolens-audit[vertex]' and use ADC

repolens init --provider bedrock --force
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_REGION=us-east-1
```

**Phase 8 aliases** (OpenAI-compatible transport; same streamed wait UX):

| Alias | Env var | Default `base_url` | Notes |
|-------|---------|--------------------|--------|
| `groq` | `GROQ_API_KEY` | `https://api.groq.com/openai/v1` | Fast CI-friendly inference |
| `mistral` | `MISTRAL_API_KEY` | `https://api.mistral.ai/v1` | |
| `openrouter` | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1` | Model ids are vendor-prefixed |
| `together` | `TOGETHER_API_KEY` | `https://api.together.xyz/v1` | |
| `fireworks` | `FIREWORKS_API_KEY` | `https://api.fireworks.ai/inference/v1` | |
| `azure` / `azure_openai` | `AZURE_OPENAI_API_KEY` | *(required)* | Pass `--base-url` (resource endpoint) + deployment as `--model` |

```bash
repolens init --provider groq --force
export GROQ_API_KEY=...

repolens init --provider azure --base-url https://<resource>.openai.azure.com/openai/v1 \
  --model <deployment> --force
export AZURE_OPENAI_API_KEY=...
```

**Escape hatch** — any other OpenAI-compatible HTTP API (LM Studio, vLLM, Cloudflare Workers AI, …):

```bash
repolens init --provider openai_compatible --model <name> \
  --base-url https://your-host/v1 --force
export REPOLENS_API_KEY="..."
```

| Provider | Env var | Notes |
|----------|---------|--------|
| `openai_compatible` | `REPOLENS_API_KEY` | Set `base_url` + `model` for that host; same streamed wait UX |

| Recipe-only host | Typical `base_url` | Phase |
|------------------|--------------------|-------|
| LM Studio | `http://127.0.0.1:1234/v1` | 8 (use `openai_compatible`) |
| vLLM / llama.cpp server | `http://127.0.0.1:8000/v1` | 8 (use `openai_compatible`) |
| Gemini OpenAI-compatible gateway | `…/v1beta/openai/` | Optional; prefer native `gemini` |
| Vertex AI / Amazon Bedrock (native) | — | Phase 9 follow-ups (not in MVP) |

#### Private GPU node (vLLM or Text Generation Inference)

Both servers speak the OpenAI `/v1` API. RepoLens uses `openai_compatible`. There is no `vllm` or `tgi` provider.

```bash
vllm serve Qwen/Qwen2.5-Coder-32B-Instruct --port 8000
```

```bash
repolens init --provider openai_compatible \
  --base-url http://vllm-cluster:8000/v1 \
  --model Qwen/Qwen2.5-Coder-32B-Instruct --force
repolens review --path . --preset changed --timeout 1800
```

Text Generation Inference uses the same `--base-url` and `--model` when that server exposes `/v1`.

- The key variable for this provider is `REPOLENS_API_KEY`. A server that does not check the key still needs some non-empty value, because the client sends one. A server that checks the key needs the real key.
- `--timeout` is the wait for the first token.
- Streaming and batching stay on the OpenAI-compatible client. A client change waits on a saved response that the current parser rejects.

**Not BYOK:** `ollama` (local) and `none` (scanners / dry-run only).

> **Restricted / Enterprise Models (e.g. Claude Mythos 5):**  
> Access to frontier models like Claude Mythos requires approval via Anthropic's Trusted Access program (`https://claude.com/form/mythos-access-interest`). If your account has access, pass `--model claude-mythos-5` to `repolens review` or `repolens sentinel`.
> 
> **Automatic Fallback Cascade (`--fallback`):**  
> By default, if a cloud API key is missing or unavailable, RepoLens automatically checks for a local Ollama instance. If Ollama is not running, it degrades gracefully to local SAST scanners and Fast-Brain static heuristics instead of failing. Use `--no-fallback` to disable fallback.

Design notes: phase-8-provider-aliases-and-recipes.md · native Gemini: phase-9-native-provider-sdks.md.

1. Sign up / sign in.  
2. Add billing if the provider requires it.  
3. Create an API key.  
4. **Copy it once** and store it in a password manager—you often cannot view it again.

Treat the key like a password. Do **not** paste it into Slack, GitHub, or a report file.

#### 2) Put the key on your computer (not in the project repo)

**macOS / Linux (current terminal session):**

```bash
export OPENAI_API_KEY="sk-your-key-here"          # OpenAI example
# export ANTHROPIC_API_KEY="..."                  # Anthropic
# export DEEPSEEK_API_KEY="..."                   # DeepSeek
```

To make it stick for new terminals, add the same line to your shell profile (`~/.zshrc` or `~/.bashrc`), or use your OS “secrets” / env management tool.

**Windows (PowerShell, current session):**

```powershell
$env:OPENAI_API_KEY = "sk-your-key-here"
```

#### 3) Tell RepoLens which provider to use *(CLI)*

Create or edit config (see [`.repolens.example.toml`](../.repolens.example.toml)), or run `repolens init`:

```toml
# ~/.config/repolens/config.toml  OR  ./.repolens.toml
[model]
provider = "openai"                 # openai | anthropic | deepseek | openai_compatible
model = "gpt-4.1"                   # use a model your account supports
api_key_env = "OPENAI_API_KEY"      # name of the env var — not the key itself
# base_url = "https://…"            # required for most openai_compatible hosts
```

Then:

```bash
repolens setup --path /path/to/your/project
repolens review --path /path/to/your/project
# or
repolens sentinel --path /path/to/your/project   # security-only
# Large repos / full audits: deep coverage is on by default
# repolens review --path /path/to/your/project --full-audit --deep
# Faster thin pass: --no-deep
```

All first-class BYOK providers and `openai_compatible` use the **same `--deep` pipeline** as Ollama—provider choice is a quality/cost/privacy multiplier, not a separate review path. Wait heartbeats show streamed output for all of them (Ollama adds `/api/ps` load detail).

#### 4) Optional — playbooks without the CLI

1. Open your **project** in an editor or LLM chat that can see the files.  
2. Follow [using-playbooks.md](./using-playbooks.md).  
3. Ask for a Markdown export if you need a saved report.

### Checklist — Option A

- [ ] Provider account created  
- [ ] API key stored safely (password manager)  
- [ ] Key set in environment variable (not committed to git)  
- [ ] Config points at provider (`repolens init`) or your LLM chat is signed in  
- [ ] You accept that **code excerpts** go to that provider during a review  

---

## Option B — Local AI on your computer (e.g. Ollama) — air-gap

### What you are doing
You install a program that runs an AI model **on your machine**. RepoLens talks to that local program. No cloud API key is required for the AI chat. This is the **air-gap** path: the model stays on this machine.

**Hardware caveat:** a deep review on this path usually wants **14B–32B+**. Thin laptops often run out of memory or take **hours**. The measured choice between this path and a cloud key is added after the benchmark in [benchmark.md](./benchmark.md).

### Steps

#### 1) Install Ollama

1. Open [https://ollama.com](https://ollama.com) and download for your OS.  
2. Install and open Ollama so it is running in the background.  
3. Confirm in a terminal:

```bash
ollama --version
```

#### 2) Download a model (one-time, needs network)

Pick a model that fits your machine (any model Ollama supports). Examples:

```bash
ollama pull qwen2.5:7b
# or: ollama pull llama3.1
ollama list   # confirm what is installed
```

Larger models need more RAM/disk. If pull fails, try a smaller model from Ollama’s library.

#### 3) Smoke-test the local model

```bash
ollama run qwen2.5:7b "Reply with the single word: pong"
# use the same name `ollama list` shows
```

You should get a short reply. Leave Ollama running.

#### 4) Point RepoLens at Ollama *(CLI)*

Installing Ollama alone is **not** enough. RepoLens does not assume a provider until you write config once:

```bash
repolens init --provider ollama
# Writes ~/.config/repolens/config.toml  (or $XDG_CONFIG_HOME/repolens/config.toml)
# Uses the first model from `ollama list` when --model is omitted
```

To pin a specific installed model:

```bash
repolens init --provider ollama --model qwen2.5:7b
```

If `~/.config/repolens/config.toml` already exists, `init` asks whether to override it. Yes shows the current provider, model, and base URL so you can keep or change each one. `--force` overwrites without asking.

That creates something like:

```toml
# ~/.config/repolens/config.toml
[model]
provider = "ollama"
model = "qwen2.5:7b"   # whatever init selected / you passed
base_url = "http://127.0.0.1:11434/v1"
# No cloud api_key_env needed
```

If you skip this step, `repolens review` errors with “No model provider configured” and (when Ollama is running) lists installed models and suggests `init`.

`init` also sets `timeout_seconds = 900` for Ollama (local models are slower than cloud APIs). Override with `--timeout`, `REPOLENS_TIMEOUT`, or edit the config.

#### 5) Run a review

```bash
repolens setup --path /path/to/your/project
repolens review --path /path/to/your/project --verbose
# Large repos: deep coverage (default) + more time, or narrow scope
# repolens review --path /path/to/your/project --full-audit --timeout 3600
# repolens review --path /path/to/your/project --mode diff --since HEAD~20
# Warm / PR-sized: --changed (skip LLM if no fingerprint delta)
# Force full pack: --full
# Thin single-shot: --no-deep
repolens adaptive status --path /path/to/your/project
```

Deep mode loads **rules by id** from the packaged registry (overridable under `.repolens/rules/`), not fixed author-machine Markdown paths. FAQ: [What is deep coverage?](./faq.md#what-is-deep-coverage).

**Adaptive cache (Phase 5):** After the first review, `.repolens/repolens.sqlite` stores fingerprints + run timings. Later `auto` runs send a smaller LLM pack. Inspect with `repolens adaptive status`. Timeout order: `--timeout` → `REPOLENS_TIMEOUT` → `[model].timeout_seconds` → recommended → provider default. Disable with `[adaptive] enabled = false`. FAQ: [What is the adaptive cache?](./faq.md#what-is-the-adaptive-cache-phase-5).

**Cloud BYOK (Phase A):** `openai` / `anthropic` / `deepseek` / `openai_compatible` use the same `--deep` pipeline as Ollama — switch with `repolens init --provider …`. Streaming wait progress works for all of them.

If you see **timed out**, the model did not finish within the HTTP limit — raise `--timeout`, use `--changed` / `--mode diff`, or run `--scanners-only` / `--dry-run` first.

Playbooks-only path still works: [using-playbooks.md](./using-playbooks.md).

### Checklist — Option B

- [ ] Ollama installed and running  
- [ ] Model pulled (`ollama pull …`)  
- [ ] Test prompt works  
- [ ] RepoLens config uses `provider = "ollama"` **(CLI)**  
- [ ] No cloud API key set (if you want a fully local path)  

### Tips

- First model download can be several GB.  
- Reviews may be slower than cloud AI on small laptops.  
- For “nothing leaves my machine,” do **not** also configure a cloud key.

---

## Option C — Checklist scanners only (no AI narrative)

### What you are doing
You install optional **security checklist tools**. They report things like leaked secrets or known-bad library versions. They do **not** write the full “here’s why and how to fix it” story—that still needs Option A or B.

### Steps

#### 1) Install Git (required)

Same as [Before any option](#before-any-option).

#### 2) Install the checklist tools you care about

Easiest with RepoLens (prompts for consent; use `--yes` in CI):

```bash
repolens plugins status
repolens plugins install all
# or: pip install -e ".[scanners]"   # Semgrep via pip; still run plugins install for gitleaks/osv
```

Or install tools yourself (any subset):

| Tool | Role | Typical install docs |
|------|------|----------------------|
| [gitleaks](https://github.com/gitleaks/gitleaks) | Find secrets in files | Project README / package managers |
| [Semgrep](https://semgrep.dev) | Pattern / SAST rules | `pip install semgrep` or their installer |
| [OSV-Scanner](https://google.github.io/osv-scanner/) | Known dependency vulnerabilities (CVE-related) | Their install guide |

Verify:

```bash
repolens plugins status
# or:
gitleaks version && semgrep --version && osv-scanner --version
```

#### 3) Enable scanners in RepoLens

```toml
[scanners]
enabled = ["gitleaks", "semgrep", "osv"]
require = false    # set true only if you want RepoLens to fail when a tool is missing
```

```bash
repolens setup --path /path/to/your/project
repolens review --path /path/to/your/project --scanners-only   # no AI story
# or combine with AI (scanners auto when present):
repolens review --path /path/to/your/project --scanners auto
```

Full flag reference: [scanners.md](./scanners.md).

### Checklist — Option C

- [ ] Git installed  
- [ ] At least one scanner available (`repolens plugins status`)  
- [ ] You understand this path does **not** replace the written AI report  
- [ ] Config lists enabled scanners (optional)  

---

## Combining options

| Combination | Result |
|-------------|--------|
| **A + C** | Cloud AI report + automated secret/CVE/SAST section |
| **B + C** | Local AI report + local scanners (strong privacy posture) |
| **A or B only** | Full narrative review; no automated CVE list until you add C |
| **C only** | Inventories and rule hits; no architecture/security narrative |

---

## Quick “which option?” flow

```text
Need a full written review with fix examples?
├─ Yes, and cloud is OK → Option A
├─ Yes, and keep AI on this PC → Option B
└─ No, only lists of secrets / known vulns → Option C

Want both understanding and inventories? → (A or B) + C
```

---

## Troubleshooting

| Problem | What to try |
|---------|-------------|
| “No provider configured” **(CLI)** | Set Option A env key + config, or Option B Ollama config |
| Cloud key rejected | Regenerate key; check billing; confirm env var name matches `api_key_env` |
| Ollama connection refused | Start the Ollama app; confirm `ollama run …` works; check `base_url` port `11434` |
| Model too slow / out of memory | Pull a smaller model; close other apps |
| Scanner not found **(CLI)** | Install the binary or set `require = false` |
| Key accidentally committed | **Rotate/revoke** the key at the provider immediately; remove from git history |

---

## See also

- [using-playbooks.md](./using-playbooks.md) — reviews **today** without the CLI  
- [faq.md](./faq.md) — short answers  
-  — product decisions  
- [`.repolens.example.toml`](../.repolens.example.toml) — config template  
