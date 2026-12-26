# Gate review report — sample (anonymized)

**Mode:** `review`  
**Generated:** 2026-10-08 14:22 UTC  
**Duration:** 12m 41s (761s)  
**Gate confidence:** 78%  
**Commit go/no-go:** no-go  
**Push go/no-go:** no-go  

> [!NOTE]
> **Sample only — fictional product.** Paths and names below are anonymized (`AcmeLedger`).
> No customer IP, secrets, or real API keys appear here.
>
> **Audit confidence & gate interpretation**  
> Gate confidence reflects review-package adequacy (checklist coverage + open severity
> penalties), **not** a “% secure” score. A clean scanner pass with unanswered checklist
> items still lowers confidence. See RepoLens `docs/faq.md` → *What do report metrics mean?*

**Two-Lane:** Fast Brain: 186 file(s) in 0.4s · Slow Brain: 120 file(s) in 698.2s ·
12m 41s · 0 critical · 1 high · 0 medium · 1 low

---

## Gate verdict

Findings are items a scanner or Fast Brain measured. Model notes are a reading list. Open questions are unfinished checklist rows. They are not findings. The findings total is Security, Reliability, and Architecture added together. Gate confidence is the lowest band score. Review completeness is how many checklist questions were answered. Neither number is a safety score.

- **Gate confidence:** 78% (lowest band score — not “% secure”)
- **Counts:** Critical 0 · High 1 · Medium 0 · Low 1

AI deep audit: 2/3 checks done — Security 1/2 · Reliability 95% · Architecture 1/1.

Findings total: 1 Low. Security 0 + Reliability 0 + Architecture 1. Does not fail the release.

_The gate uses scanners and Fast Brain only. The AI audit is scored separately and never
changes the gate verdict._

## Plan to fix

Work to do next. Fix before launch is a confirmed Critical or High. Only a confirmed Critical or High fails the release. If time permits is a confirmed Medium or Low. A confirmed Medium or Low does not. Complexity rows are functions Fast Brain measured above its threshold.

### Fix before launch

1. **Webhook HMAC comparison uses `==` (timing-leak risk)** (`src/acmeledger/webhooks/stripe_receiver.py:88`) — Use `hmac.compare_digest` (or Stripe’s official SDK verifier) and reject on mismatch before parsing the body.

### If time permits

1. **Import cycle between billing and notifications** (cycle group: `acmeledger.billing` ↔ `acmeledger.notifications`) — Extract shared money formatting to `acmeledger.money` so the dependency is one-way.

### Complexity to simplify

1. `reconcile_day` (`src/acmeledger/billing/reconcile.py:40`) — cyclomatic 18, cognitive 24. Extract helpers or replace deep conditionals with early returns, then re-measure.

## Security

### Security · High · Webhook HMAC comparison uses `==` (timing-leak risk)

`src/acmeledger/webhooks/stripe_receiver.py:88` · Review note (llm) · sec.webhook · `a1b2c3d4e5f67890`

Why: The Stripe webhook handler compares the computed HMAC digest to the `Stripe-Signature` header with Python’s `==`. That comparison is not constant-time, so an attacker who can measure response latency may recover the signing secret byte by byte.
Impact: Forged webhook events can mark invoices paid, create phantom refunds, or trigger fulfilment without a real charge.
Fix: Use `hmac.compare_digest` (or Stripe’s official SDK verifier) and reject on mismatch before parsing the body (before launch).

**Code example**

```python
# Before (timing-variable)
if computed_sig == header_sig:
    handle_event(payload)

# After (constant-time)
import hmac

if not hmac.compare_digest(computed_sig, header_sig):
    raise UnauthorizedWebhook("bad signature")
handle_event(payload)
```

---

## Reliability

_No findings in this band._

---

## Architecture

### Architecture · Low · Import cycle between billing and notifications

`acmeledger/billing/ledger.py:1` · Confirmed (graph) · arch.import_cycles · `f0e1d2c3b4a59687`

Why: Runtime import graph reports one strongly connected component of size 2. `billing.ledger` imports `notifications.emailer` for receipt sends; `notifications.emailer` imports `billing.ledger` for amount formatting.
Impact: Hot-reload, testing, and layering suffer if this score rises above baseline.
Fix: Extract shared money formatting to `acmeledger.money` so the dependency is one-way (if time permits).

---

## Model notes

The model wrote these. They do not change Critical, High, Medium, or Low.

- Prefer Stripe’s `Webhook.construct_event` over hand-rolled HMAC when the SDK is already a dependency.
- Complexity hotspot: `reconcile_day` (`src/acmeledger/billing/reconcile.py:40`) — cyclomatic 18 / cognitive 24; extract day-part helpers before adding tax jurisdictions.

## Automated scanners

- **gitleaks**: `ran` (0 finding(s))
- **semgrep**: `ran` (0 finding(s))
- **osv**: `ran` (0 finding(s))
- **trivy**: `ran` (0 finding(s))
- **checkov**: `ran` (0 finding(s))

## Quality scorecard (Fast Brain)

| Signal | Count | Files |
|--------|------:|-------|
| [Mega-files (>500 lines, KISS / SRP)](#p2-bugs-reliability-performance) | 0 | — |
| [Deep nesting (KISS)](#p2-bugs-reliability-performance) | 1 | `reconcile.py` |
| [Near-clone clusters (DRY)](#p3-architecture-quality) | 0 | — |
| Files scanned | 186 | — |

## Complexity (Fast Brain)

| Metric | Value | Rule / Status |
|--------|------:|---------------|
| Functions analysed | 412 | complexity.enabled = true |
| Hotspot limit | 10 | complexity.hotspot_limit |
| Sent to the model | 5 | complexity.top_n_ai_explanations |
| Cyclomatic High cutoff | 20 | complexity.cyclomatic_high |
| Cognitive High cutoff | 25 | complexity.cognitive_high |
| Medium (cyclo 11–20 or cog 16–25) | 9 | Informational — does not enter Plan to fix or fail gate |
| Above High (cyclo > 20 or cog > 25) | 0 | Pass — rows above this enter Plan to fix |
| Max cyclomatic | 18 | High cutoff > 20 (Pass) |
| Max cognitive | 24 | High cutoff > 25 (Pass) |

### Highest cognitive scores

| File | Function | Line | Cyclomatic | Cognitive | Band |
|------|----------|-----:|----------:|----------:|------|
| `src/acmeledger/billing/reconcile.py` (imported by 3) | `reconcile_day` | 40 | 18 | 24 | Medium |
| `src/acmeledger/webhooks/stripe_receiver.py` | `dispatch` | 120 | 14 | 19 | Medium |

## Import graph

| Metric | Value |
|--------|------:|
| Status | ok |
| Packages | 1 |
| Modules | 64 |
| Cycle groups | 1 |
| Cyclicity | 4 |

_Deterministic Python import cycles (grimp) — DIP / module-boundary layering signal, not an architecture certification._

## Review questions

Open questions are the remaining checklist. Each other group records how a question was
closed. The id in parentheses is the row in the coverage list. One unanswered question
lowers its band by 4 points.

- **1 open · 2 tied to a finding**

### Open

- [ ] Multi-tenant data isolation (sec.tenant_isolation). No finding and no measured fact closed this question.

### Tied to a finding

- Webhook / callback authenticity (sec.authn_authz). Finding: “Webhook HMAC comparison uses `==`” · Security · High.
- Import layering / DIP (arch.import_cycles). Finding: “Import cycle between billing and notifications” · Architecture · Low.

## Metrics

**Gate** = adequacy of *this review package* for a go/no-go style decision — **not**
“% secure” or an architecture grade.

| Metric | Value | Meaning |
|--------|-------|---------|
| Gate confidence | 78% | Lowest band, then a penalty for open Critical/High. Not “% secure.” |
| Critical | 0 | Scanner and Fast Brain findings at Critical |
| High | 1 | Scanner and Fast Brain findings at High |
| Medium | 0 | Do not change the percentages |
| Low | 1 | Do not change the percentages |
| Duration | 12m 41s | Wall-clock time for this review |
| Fast Brain files | 186 | Whole-tree heuristics |
| LLM pack files | 120 | Files sent to the model |
| Security audit confidence | 78% | Security checklist + Critical/High security findings |
| Reliability audit confidence | 95% | Reliability checklist + Critical/High reliability findings |
| Architecture audit confidence | 88% | Architecture checklist + Critical/High architecture findings |

### How these % are calculated

- **Gate** is the lowest band, then a penalty for missed checklist ids and open C/H.
- Medium and Low findings do not change these percentages.
- Full arithmetic: RepoLens `docs/faq.md` → *What do report metrics mean?*

## Durability gaps

- [ ] Add webhook signature tests (happy / bad sig / replay window).
- [ ] Keep CodeQL + Semgrep in CI; RepoLens complements — does not displace — those engines.
- [ ] Two-Lane: Fast Brain sees 186 file(s); LLM sample pool is 120.

## Provenance

- **RepoLens**: `0.1.2`
- **Git SHA**: `deadbeef0123456789abcdef0123456789abcdef` *(sample)*
- **Dirty tree**: no
- **Model**: `openai` / `gpt-4.1-mini` *(BYOK sample — minutes-scale; not local 32B)*
- **Scanners**: gitleaks, semgrep, osv, trivy, checkov
- **LLM bypassed**: no

---

*End of sample. Generate your own with `repolens audit --path ./your-repo --out ./reports` (or `repolens review --preset release`).*
