# Running RepoLens in CI

Use the official **GitHub Action** (composite) or a small shell script (Bitbucket Pipelines, generic CI).

## Pre-commit

Fast Brain only. No model and no scanner binaries. It does not scan file contents for secrets. On this checkout, about 1,000 files took about 2 seconds.

```yaml
- repo: https://github.com/vksvicky/RepoLens
  rev: v1.3.1
  hooks:
    - id: repolens-fast
```

Pin `rev` to `v1.3.1`.

```bash
repolens hook fast
```

The hook blocks at MEDIUM. A project that turns on CI triage still fails this hook on a Fast Brain medium finding. `repolens review --ci` keeps the scanner-only gate.

## Pull request and scheduled audit

Two jobs. The pull request job does not call a model. The weekly or monthly job is the full audit.

Weekly cron: `0 6 * * 1`. Monthly cron: `0 6 1 * *`. Use one of them.

### 1. Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install "repolens-audit[scanners]==1.3.1"
repolens plugins install all --yes
repolens setup --path .
```

`setup` writes `.repolens.toml` skip paths. Scanners honor that list. A finding under a skipped path is dropped from the report. A CI job that already has `.repolens.toml` can skip this step. `init` is only needed when the job calls a model.

### 2. Pull request

```bash
repolens review --path . --out reports --format both --sarif \
  --preset pr \
  --scanners gitleaks,semgrep,osv,trivy,checkov \
  --fail-on HIGH \
  --require-scanners
```

Exit 1 fails the build.

### 3. Weekly or monthly

Set a cloud key (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`, or `REPOLENS_API_KEY`) or run on a machine that already has Ollama.

```bash
repolens review --path . --out reports --format both --sarif \
  --preset release \
  --scanners gitleaks,semgrep,osv,trivy,checkov \
  --timeout 7200 \
  --require-scanners \
  --verbose
```

### GitHub Actions

```yaml
name: RepoLens
on:
  pull_request:
  schedule:
    - cron: "0 6 * * 1"
jobs:
  pull-request:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install
        run: |
          python -m venv .venv
          . .venv/bin/activate
          pip install "repolens-audit[scanners]==1.3.1"
          repolens plugins install all --yes
      - name: Review
        run: |
          . .venv/bin/activate
          repolens review --path . --out reports --format both --sarif \
            --preset pr \
            --scanners gitleaks,semgrep,osv,trivy,checkov \
            --fail-on HIGH \
            --require-scanners
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: repolens-pr
          path: reports/
  weekly:
    if: github.event_name == 'schedule'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install
        run: |
          python -m venv .venv
          . .venv/bin/activate
          pip install "repolens-audit[scanners]==1.3.1"
          repolens plugins install all --yes
      - name: Audit
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: |
          . .venv/bin/activate
          repolens review --path . --out reports --format both --sarif \
            --preset release \
            --scanners gitleaks,semgrep,osv,trivy,checkov \
            --timeout 7200 \
            --require-scanners \
            --verbose
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: repolens-weekly
          path: reports/
```

### Jenkins

1. New Pipeline job from this `Jenkinsfile`.
2. Add the cloud key as credential id `openai-api-key`, or leave that line out on an Ollama agent.

```groovy
pipeline {
  agent any
  triggers { cron('H 6 * * 1') }
  stages {
    stage('Install') {
      steps {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          python3 -m venv .venv
          . .venv/bin/activate
          pip install "repolens-audit[scanners]==1.3.1"
          repolens plugins install all --yes
        '''
      }
    }
    stage('Pull request') {
      when { changeRequest() }
      steps {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          . .venv/bin/activate
          repolens review --path . --out reports --format both --sarif \
            --preset pr \
            --scanners gitleaks,semgrep,osv,trivy,checkov \
            --fail-on HIGH \
            --require-scanners
        '''
      }
    }
    stage('Weekly audit') {
      when { triggeredBy 'TimerTrigger' }
      environment {
        OPENAI_API_KEY = credentials('openai-api-key')
      }
      steps {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          . .venv/bin/activate
          repolens review --path . --out reports --format both --sarif \
            --preset release \
            --scanners gitleaks,semgrep,osv,trivy,checkov \
            --timeout 7200 \
            --require-scanners \
            --verbose
        '''
      }
    }
  }
  post {
    always {
      archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
    }
  }
}
```

### Bitbucket Pipelines

1. Commit `bitbucket-pipelines.yml`.
2. Repository settings → Pipelines → Schedules → custom pipeline `weekly-audit` → weekly.

```yaml
image: python:3.12
pipelines:
  pull-requests:
    "**":
      - step:
          name: RepoLens pull request
          script:
            - python -m venv .venv
            - . .venv/bin/activate
            - pip install "repolens-audit[scanners]==1.3.1"
            - repolens plugins install all --yes
            - |
              repolens review --path . --out reports --format both --sarif \
                --preset pr \
                --scanners gitleaks,semgrep,osv,trivy,checkov \
                --fail-on HIGH \
                --require-scanners
          artifacts:
            - reports/**
  custom:
    weekly-audit:
      - step:
          name: RepoLens weekly audit
          script:
            - python -m venv .venv
            - . .venv/bin/activate
            - pip install "repolens-audit[scanners]==1.3.1"
            - repolens plugins install all --yes
            - |
              repolens review --path . --out reports --format both --sarif \
                --preset release \
                --scanners gitleaks,semgrep,osv,trivy,checkov \
                --timeout 7200 \
                --require-scanners \
                --verbose
          artifacts:
            - reports/**
```

Put `OPENAI_API_KEY` in repository variables, secured.

### Bitbucket Code Insights

The review writes `reports/bitbucket-insights.json`. The pipeline posts that file. RepoLens does not call Bitbucket. Set a secured repository variable `BITBUCKET_TOKEN`. Annotations go up in batches of at most 100. The post runs even when the review exits non-zero, and the step then exits with the review's status, while a failed post exits with the post's status.

The report URL is `PUT https://api.bitbucket.org/2.0/repositories/${BITBUCKET_WORKSPACE}/${BITBUCKET_REPO_SLUG}/commit/${BITBUCKET_COMMIT}/reports/repolens`.

The annotations URL is `POST https://api.bitbucket.org/2.0/repositories/${BITBUCKET_WORKSPACE}/${BITBUCKET_REPO_SLUG}/commit/${BITBUCKET_COMMIT}/reports/repolens/annotations`.

```yaml
image: python:3.12
pipelines:
  pull-requests:
    "**":
      - step:
          name: RepoLens pull request
          script:
            - pip install "repolens-audit[scanners]==1.3.1"
            - repolens plugins install all --yes
            - |
              status=0
              repolens review --path . --out reports --format both \
                --preset pr --scanners gitleaks,semgrep,osv,trivy,checkov \
                --fail-on HIGH --require-scanners --bitbucket-insights || status=$?
              post_status=0
              python - <<'PY' || post_status=$?
              import json, os, urllib.request
              report_id = "repolens"
              root = (
                  "https://api.bitbucket.org/2.0/repositories/"
                  f"{os.environ['BITBUCKET_WORKSPACE']}/{os.environ['BITBUCKET_REPO_SLUG']}"
                  f"/commit/{os.environ['BITBUCKET_COMMIT']}/reports/{report_id}"
              )
              token = os.environ["BITBUCKET_TOKEN"]
              payload = json.load(open("reports/bitbucket-insights.json", encoding="utf-8"))
              def send(url, body, method):
                  data = json.dumps(body).encode()
                  req = urllib.request.Request(url, data=data, method=method)
                  req.add_header("Authorization", "Bearer " + token)
                  req.add_header("Content-Type", "application/json")
                  urllib.request.urlopen(req)
              send(root, payload["report"], "PUT")
              notes = payload["annotations"]
              for start in range(0, len(notes), 100):
                  send(root + "/annotations", notes[start:start + 100], "POST")
              PY
              if [ "$post_status" -ne 0 ]; then
                exit "$post_status"
              fi
              exit "$status"
          artifacts:
            - reports/**
```

### GitLab CI

1. Commit `.gitlab-ci.yml`.
2. Build → Pipeline schedules → cron `0 6 * * 1` → target branch `main`.

```yaml
stages: [test]
repolens-pr:
  image: python:3.12-slim
  stage: test
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
  before_script:
    - pip install "repolens-audit[scanners]==1.3.1"
    - repolens plugins install all --yes
  script:
    - |
      repolens review --path . --out reports --format both --sarif \
        --preset pr \
        --scanners gitleaks,semgrep,osv,trivy,checkov \
        --fail-on HIGH \
        --require-scanners \
        --gitlab-codequality
  artifacts:
    when: always
    paths: [reports/]
    reports:
      codequality: reports/gl-code-quality-report.json
repolens-weekly:
  image: python:3.12-slim
  stage: test
  rules:
    - if: $CI_PIPELINE_SOURCE == "schedule"
  before_script:
    - pip install "repolens-audit[scanners]==1.3.1"
    - repolens plugins install all --yes
  script:
    - |
      repolens review --path . --out reports --format both --sarif \
        --preset release \
        --scanners gitleaks,semgrep,osv,trivy,checkov \
        --timeout 7200 \
        --require-scanners \
        --gitlab-codequality \
        --verbose
  artifacts:
    when: always
    paths: [reports/]
    reports:
      codequality: reports/gl-code-quality-report.json
```

Put `OPENAI_API_KEY` in CI/CD variables, masked.

GitLab reads `reports/gl-code-quality-report.json` as the merge-request code-quality widget. The file includes scanner and Fast Brain findings that have a path and a line. An LLM finding is included only when its location was verified.

### CircleCI

1. Commit `.circleci/config.yml`.
2. Project settings → Triggers → Add scheduled trigger is not used here. The schedule is in the workflow below.

```yaml
version: 2.1
jobs:
  repolens-pr:
    docker:
      - image: cimg/python:3.12
    steps:
      - checkout
      - run: pip install "repolens-audit[scanners]==1.3.1" && repolens plugins install all --yes
      - run: |
          repolens review --path . --out reports --format both --sarif \
            --preset pr \
            --scanners gitleaks,semgrep,osv,trivy,checkov \
            --fail-on HIGH \
            --require-scanners
      - store_artifacts:
          path: reports
  repolens-weekly:
    docker:
      - image: cimg/python:3.12
    steps:
      - checkout
      - run: pip install "repolens-audit[scanners]==1.3.1" && repolens plugins install all --yes
      - run: |
          repolens review --path . --out reports --format both --sarif \
            --preset release \
            --scanners gitleaks,semgrep,osv,trivy,checkov \
            --timeout 7200 \
            --require-scanners \
            --verbose
      - store_artifacts:
          path: reports
workflows:
  pull-request:
    jobs:
      - repolens-pr:
          filters:
            branches:
              ignore: main
  weekly:
    triggers:
      - schedule:
          cron: "0 6 * * 1"
          filters:
            branches:
              only: main
    jobs:
      - repolens-weekly
```

Put `OPENAI_API_KEY` in a project environment variable.

### Azure DevOps

1. Commit `azure-pipelines.yml`.
2. Pipelines → Edit → Triggers → Scheduled → weekly, branch `main`.

```yaml
trigger: none
pr:
  - main
schedules:
  - cron: "0 6 * * 1"
    displayName: Weekly RepoLens audit
    branches:
      include: [main]
    always: true
pool:
  vmImage: ubuntu-latest
steps:
  - task: UsePythonVersion@0
    inputs:
      versionSpec: "3.12"
  - script: |
      pip install "repolens-audit[scanners]==1.3.1"
      repolens plugins install all --yes
      if [ "$(Build.Reason)" = "Schedule" ]; then
        repolens review --path . --out reports --format both --sarif \
          --preset release \
          --scanners gitleaks,semgrep,osv,trivy,checkov \
          --timeout 7200 \
          --require-scanners \
          --verbose
      else
        repolens review --path . --out reports --format both --sarif \
          --preset pr \
          --scanners gitleaks,semgrep,osv,trivy,checkov \
          --fail-on HIGH \
          --require-scanners
      fi
    displayName: RepoLens
    env:
      OPENAI_API_KEY: $(OPENAI_API_KEY)
  - task: PublishBuildArtifacts@1
    condition: always()
    inputs:
      PathtoPublish: reports
      ArtifactName: repolens-reports
```

### Buildkite

1. New pipeline from `pipeline.yml` in the repo.
2. Pipeline settings → Schedules → cron `0 6 * * 1` → branch `main` → env `REPOLENS_SCHEDULE=1`.

```yaml
steps:
  - label: ":mag: RepoLens"
    command: |
      python3 -m venv .venv
      . .venv/bin/activate
      pip install "repolens-audit[scanners]==1.3.1"
      repolens plugins install all --yes
      if [ "${REPOLENS_SCHEDULE:-}" = "1" ]; then
        repolens review --path . --out reports --format both --sarif \
          --preset release \
          --scanners gitleaks,semgrep,osv,trivy,checkov \
          --timeout 7200 \
          --require-scanners \
          --verbose
      else
        repolens review --path . --out reports --format both --sarif \
          --preset pr \
          --scanners gitleaks,semgrep,osv,trivy,checkov \
          --fail-on HIGH \
          --require-scanners
      fi
    artifact_paths: "reports/**/*"
```

Put `OPENAI_API_KEY` in the weekly schedule environment, not in the pull request step.

## GitHub Actions

**Default PR path:** prefer scanners-only / triage — e.g. Action `run: auto` or CLI  
`repolens review --preset pr` (zero LLM; add `--ci --fail-on HIGH` when the job must fail the PR).  
Reserve `repolens audit` / `--preset release` for scheduled or release due diligence.

### Minimal (dry-run)

```yaml
jobs:
  repolens:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: vksvicky/RepoLens@v1.3.1   # or @main while iterating
        with:
          path: .
          run: dry-run
          fail-on: ""
          install-plugins: "false"
```

### Recommended default (`run: auto` + triage)

- Always runs enabled scanners when tools resolve  
- **`--ci` (Action default):** triage routing — LLM **bypassed** when scanners are clean at the severity floor; on hits, LLM runs on hit files only (not a full-repo deep)  
- Runs the LLM path **only** if a key secret is present (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`, or `REPOLENS_API_KEY`)  
- Without a key → `--scanners-only` (still gated by `--fail-on`)  
- **`--fail-on` in CI** prefers **scanner-sourced** findings (LLM narrative does not sole-gate the build)

```yaml
jobs:
  repolens:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: vksvicky/RepoLens@main
        with:
          path: .
          mode: review          # or sentinel | architecture
          run: auto             # dry-run | scanners-only | llm | auto
          fail-on: HIGH
          scanners: auto
          ci: "true"            # Phase 6.3 triage (default)
          sarif: "true"         # Phase 6.4 anchored SARIF (default)
          pr-summary: "true"    # Phase 6.8 job summary + annotations (default)
          install-from: local   # install the Action’s own checkout (default)
          install-plugins: "true"
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}  # optional
      - uses: actions/upload-artifact@v4
        if: always
        with:
          name: repolens-reports
          path: reports/
```

### PR suggested-fix summary (Phase 6.8)

After review, the Action (when `pr-summary: true`) runs:

```bash
repolens pr-summary --reports-dir reports --github-summary --annotate
```

- Appends a **Critical/High** suggested-fix section to the job’s `$GITHUB_STEP_SUMMARY` (code examples included; no auto-commit)
- Emits GitHub workflow commands: `::error` for Critical, `::warning` for High (file/line when the path is safe)
- Does **not** post PR review comments unless you opt in (below)

#### Optional inline PR review comments (#29)

```yaml
with:
  pr-summary: true
  pr-review-comments: true   # default false
permissions:
  contents: read
  pull-requests: write
```

Or CLI: `repolens pr-summary --reports-dir reports --post-review-comments --pr 123`

Anti-spam: **max 3** Critical/High comments; re-runs **edit in place** using an HTML fingerprint marker; lines missing from the PR diff are skipped (no pile-on).

Local / other CI:

```bash
repolens review --ci --scanners auto --fail-on HIGH --format both --sarif --out reports
repolens pr-summary --reports-dir reports          # Markdown to stdout
repolens pr-summary --reports-dir reports --annotate   # also print ::error / ::warning
```

### Enterprise PR recipe (CLI)

```bash
repolens review --ci --scanners auto --fail-on HIGH --format both
# equivalent intent: scanners gate; LLM explains hit snippets only; no full-tree deep
```

Full `--deep` reviews are for **scheduled / release audits**, not every PR. Budget honesty: clean PRs are typically scanners-only (seconds–minutes); do not assume a hard “&lt;5 minutes” SLA when the model runs.

### Python cyclicity ratchet (fast gate, G2)

Separate job or step — graph-only, no API key. Commit `.repolens/baseline.json` after `repolens baseline set`. FAQ: [cyclicity ratchet ladder](./faq.md#cyclicity-ratchet-baseline-g2).

**GitHub Actions**

```yaml
      - name: Cyclicity ratchet (Rule 1)
        run: repolens check --diff --require-baseline --path .
```

**pre-commit** (local hook)

```yaml
      - id: repolens-cyclicity-ratchet
        name: repolens cyclicity ratchet
        entry: repolens check --diff --require-baseline --path .
        language: system
        pass_filenames: false
```

Design: phase-6.x §6.3 · blog: enterprise-scale-llm-review-ci

### Inputs

| Input | Default | Notes |
|-------|---------|-------|
| `path` | `.` | Consumer workspace path |
| `mode` | `review` | `review` \| `sentinel` \| `architecture` |
| `run` | `auto` | See above |
| `fail-on` | `HIGH` | Empty string disables; with `ci`, scanner findings only |
| `scanners` | `auto` | Same as CLI |
| `require-scanners` | `false` | |
| `ci` | `true` | Triage routing (`--ci`) |
| `sarif` | `true` | Write anchored SARIF |
| `pr-summary` | `true` | Job summary + `::error`/`::warning` annotations |
| `reports-dir` | `reports` | Output directory under `path` |
| `install-from` | `local` | `local` (action checkout) \| `pypi` \| `git` |
| `version` | `1.3.1` | Used when `install-from=pypi` |
| `install-plugins` | `true` | `repolens plugins install all --yes` |

Reference workflow in this repo: [`.github/workflows/repolens-example.yml`](../.github/workflows/repolens-example.yml) · Action: [`action.yml`](../action.yml)

The Marketplace listing uses this existing `action.yml`. The steps are in [publishing.md](./publishing.md#github-marketplace). This checkout does not publish the listing.

## Bitbucket Pipelines (script)

```yaml
image: python:3.12

pipelines:
  default:
    - step:
        name: RepoLens
        script:
          - pip install "repolens-audit[scanners]==1.3.1"
          # Fallback (unreleased tip): pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"
          - repolens plugins install all --yes
          - |
            python - <<'PY'
            import os, subprocess
            from repolens.ci_args import BuildReviewArgv, build_review_argv
            argv = build_review_argv(BuildReviewArgv(
                mode="review",
                path=".",
                run=os.environ.get("REPOLENS_RUN", "auto"),
                fail_on=os.environ.get("REPOLENS_FAIL_ON", "HIGH"),
                require_scanners=True,
            ))
            raise SystemExit(subprocess.call(argv))
            PY
        artifacts:
          - reports/**
```

Set repository variables / secured variables for API keys the same way as other CI secrets.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | `--fail-on` threshold hit |
| 2 | Usage / missing required scanners / `run=llm` without key |
| 3 | Source/clone error |
| 4 | LLM/provider error |

## Anchored SARIF + SBOM (Phase 6.4 / 6.2)

```bash
repolens review --ci --scanners auto --fail-on HIGH --format both --sarif
# writes reports/*.sarif.json (verified locations only) + sbom.cdx.json when Trivy is available
```

**SARIF rule:** scanner findings use trusted file/line; LLM/heuristic findings are included **only** when `anchorQuote` resolves in the cited file. Unresolved locations stay in Markdown/JSON with a “location unverified” note — they are **never** emitted to SARIF.

### Upload to GitHub code scanning (GHAS)

One Action run writes the SARIF file, the job summary, and the check annotations. Upload that file. Do not start a second review.

`pr-summary` fills the job summary and the check annotations. `upload-sarif` fills Security → Code scanning. A finding without a verified location stays in the job summary and the Markdown report, and is absent from the SARIF file.

```yaml
permissions:
  contents: read
  security-events: write
  pull-requests: write

jobs:
  repolens:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: vksvicky/RepoLens@main
        with:
          path: .
          run: auto
          fail-on: HIGH
          ci: "true"
          sarif: "true"
          pr-summary: "true"
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: reports/
```

Sonar / other ASPM: ingest the same SARIF as an external issues file, or archive `reports/**` (JSON + SARIF + `sbom.cdx.json`) as CI artifacts. RepoLens does **not** host an ASPM portal.

Design: phase-6.x §6.4

### Import external SARIF (companion gate)

When CodeQL, SonarQube, ESLint, or another step already produces SARIF 2.1, merge it into one RepoLens gate instead of a custom jq/shell aggregator:

```bash
TARGET="${GITHUB_WORKSPACE:-.}"
# Upstream jobs write e.g. codeql.sarif / sonar.sarif / eslint.sarif
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/codeql.sarif" \
  --import-sarif "$TARGET/eslint.sarif" \
  --require-sarif-import \
  --format both --fail-on HIGH
```

- **`--fail-on`** controls whether the job exits **1** (machine gate). **`--format md` / `both` / PDF export** are for human or archival reports — independent of the gate.
- **`--require-sarif-import`** exits **2** if any listed SARIF path is missing or unreadable (default without the flag: soft-fail and continue).
- Imported findings are `source=scanner`; Markdown **Automated scanners** lists each file as `sarif:<driver>` (e.g. `sarif:ESLint`).
- Combine with native RepoLens scanners (`--scanners auto`) when you want gitleaks/semgrep/OSV in the same run.

Details: [scanners.md](./scanners.md#import-third-party-sarif-codeql-sonar-eslint-).

### Companion recipes (Sonar / Qodana / Brakeman / PMD / Bearer / Nuclei / ZAP)

RepoLens **refuses native** Sonar, Qodana, Brakeman, and PMD engines. Generate SARIF upstream, then import. Optional: add `repolens check --diff` (cyclicity ratchet) and a Slow Brain executive pack on milestones.

**SonarQube / SonarCloud** (export SARIF via your scanner/CI plugin; names vary):

```bash
# After sonar-scanner (or CI step) writes sonar.sarif
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/sonar.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

**JetBrains Qodana** (`qodana.sarif.json` is the usual artifact):

```bash
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/qodana.sarif.json" --require-sarif-import \
  --format both --fail-on HIGH
```

**Brakeman** (Ruby):

```bash
brakeman -o "$TARGET/brakeman.sarif" -f sarif
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/brakeman.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

**PMD** (Java / Apex / …):

```bash
pmd check -d "$TARGET" -f sarif -r "$TARGET/pmd.sarif"
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/pmd.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

**Bearer** (document-only path; no RepoLens plugin required):

```bash
bearer scan "$TARGET" --format=sarif --output="$TARGET/bearer.sarif"
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/bearer.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

**ast-grep** (structural search; not a RepoLens scanner):

```bash
ast-grep scan --format sarif > "$TARGET/reports/ast-grep.sarif.json"
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/reports/ast-grep.sarif.json" --require-sarif-import \
  --format both --fail-on HIGH
```

**KICS** (infrastructure as code; not a RepoLens scanner). KICS writes `results.sarif` in the output directory:

```bash
kics scan -p "$TARGET" --report-formats sarif -o "$TARGET/reports"
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/reports/results.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

**Nuclei**, **OWASP ZAP**, and **AppCheck NG** test the running application. RepoLens does not run Nuclei or ZAP, and it does not run AppCheck NG or crawl a URL. The scanner catalog stays Gitleaks, Semgrep, OSV, Trivy, and Checkov. A result that points at a file inside the repository is imported as that file. A result whose location is an `http` or `https` URL is a confirmed finding labeled `(runtime)` with that URL. A location that is neither an in-repo file nor an `http` or `https` URL is still dropped.

AppCheck NG writes whatever SARIF that product already exports. Point `--import-sarif` at that file:

```bash
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/reports/appcheck.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

Nuclei writes SARIF with `-sarif-export`:

```bash
nuclei -u "$TARGET_URL" -sarif-export "$TARGET/reports/nuclei.sarif"
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/reports/nuclei.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

`zap-baseline.py` writes ZAP JSON, not SARIF. Use an automation plan with the `sarif-json` template. ZAP appends `.json`, so `reportFile: zap.sarif` becomes `zap.sarif.json`:

```bash
mkdir -p "$TARGET/reports"
cat > "$TARGET/reports/zap-plan.yaml" <<YAML
env:
  contexts:
    - name: target
      urls:
        - ${TARGET_URL}
  parameters:
    failOnError: false
jobs:
  - type: spider
    parameters:
      context: target
      url: ${TARGET_URL}
      maxDuration: 1
  - type: passiveScan-wait
    parameters:
      maxDuration: 2
  - type: report
    parameters:
      template: sarif-json
      reportDir: /zap/wrk
      reportFile: zap.sarif
      reportTitle: ZAP baseline
YAML
docker run --rm -v "$TARGET/reports:/zap/wrk:rw" -t ghcr.io/zaproxy/zaproxy:stable \
  zap.sh -cmd -autorun /zap/wrk/zap-plan.yaml
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/reports/zap.sarif.json" --require-sarif-import \
  --format both --fail-on HIGH
```

ASPM portals (Aikido, Snyk AppRisk, …): keep RepoLens local; feed them RepoLens **`--sarif`** export + CycloneDX SBOM — do not expect a hosted RepoLens ASPM UI.

### Companion recipes (radon / ESLint complexity)

Native RepoLens complexity covers **Python** today. For other tools / languages, emit SARIF and import:

**radon** (Python — optional cross-check alongside native Fast Brain):

```bash
# Example: convert radon JSON to SARIF via your preferred bridge, or run ESLint-style exporters.
# Prefer native RepoLens complexity for Python; use import when radon is already in CI.
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/radon.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

**ESLint** `complexity` rule (JS/TS):

```bash
npx eslint . --format @microsoft/eslint-formatter-sarif --output-file "$TARGET/eslint.sarif"
repolens review --path "$TARGET" --out "$TARGET/reports" --scanners-only \
  --import-sarif "$TARGET/eslint.sarif" --require-sarif-import \
  --format both --fail-on HIGH
```

Native multi-language parsers (tree-sitter) land behind `pip install "repolens-audit[graph]"` (#95). SARIF companions remain the path for tools we do not parse (CodeQL, ESLint, Java complexity).

## Adaptive cache in CI

Ephemeral agents usually start **cold**. Prefer:

```toml
# .repolens.toml on the CI agent / checked in for CI profiles
[adaptive]
enabled = false
```

Or wipe `.repolens/` at the start of each job.

**Warm packs (optional):** restore and save `.repolens/repolens.sqlite` with your CI cache, keyed by **repo + branch** (never share one DB across unrelated repositories on a multi-tenant agent). Fingerprints are path/hash only; do **not** enable content FTS learning (`repolens learn`) on shared CI disks without a retention policy.

Long-lived / shared agents: treat `.repolens/` as workspace-local; clean between unrelated jobs.

## Corporate CI (Phase 7)

GitHub Action and Bitbucket (above) remain first-class. Phase 7 adds **Jenkins**, **CircleCI**, and **GitLab CI** recipes plus delivery patterns. RepoLens does **not** ship a hosted dashboard — archive `reports/**` and plug into your tools.

Shared CLI shape for PR / merge gates (prefer scanners; optional LLM when a key is present):

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install "repolens-audit[scanners]==1.3.1"
# Fallback (unreleased tip): pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"
repolens plugins install all --yes
repolens review --path . --out ./reports --format both --sarif \
  --ci --scanners auto --fail-on HIGH --require-scanners
# Exit 1 → fail-on threshold · exit 2 → missing scanners / usage.
# Prefer --scanners-only when policy forbids sending code to cloud LLMs.
# Do not soft-ignore plugins install in CI — a silent scanner miss skips the gate.
```

Artifacts typically include:

| Artifact | Notes |
|----------|--------|
| `reports/gate_review_report_*.md` | Human gate report |
| `reports/*.json` | `FindingReport` JSON (`--format both`) |
| `reports/*.sarif.json` | Anchored SARIF (`--sarif`) |
| `reports/sbom.cdx.json` | CycloneDX when Trivy is available |

Treat report Markdown/JSON as **internal** — they may contain paths and code excerpts.

### Jenkins (Declarative Pipeline)

```groovy
pipeline {
  agent any
  environment {
    // Optional — omit for scanners-only / private Ollama runners
    OPENAI_API_KEY = credentials('openai-api-key')
  }
  stages {
    stage('RepoLens') {
      steps {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          python3 -m venv .venv
          . .venv/bin/activate
          pip install -U pip
          pip install "repolens-audit[scanners]==1.3.1"
          # Fallback (unreleased tip): pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"
          repolens plugins install all --yes
          # Prefer scanners-only when no cloud key / policy forbids LLM egress:
          #   --scanners-only
          repolens review --path . --out ./reports --format both --sarif \
            --ci --scanners auto --fail-on HIGH --require-scanners
        '''
      }
    }
  }
  post {
    // Archive even when --fail-on exits 1 (gate failure is when reports matter most)
    always {
      archiveArtifacts artifacts: 'reports/**', fingerprint: true, allowEmptyArchive: true
      // Optional: email via Jenkins Email Extension / corporate SMTP (RepoLens has no SMTP)
      // emailext(
      //   subject: "RepoLens ${env.JOB_NAME} #${env.BUILD_NUMBER}",
      //   body: "See attached gate report / build artifacts.",
      //   attachmentsPattern: 'reports/gate_review_report_*.md',
      //   to: '${DEFAULT_RECIPIENTS}'
      // )
    }
  }
}
```

Exit codes: `0` success · `1` `--fail-on` hit · `2` usage · see [Exit codes](#exit-codes).

### CircleCI

```yaml
version: 2.1
jobs:
  repolens:
    docker:
      - image: cimg/python:3.12
    steps:
      - checkout
      - run:
          name: Install RepoLens
          command: |
            pip install -U pip
            pip install "repolens-audit[scanners]==1.3.1"
            # Fallback (unreleased tip): pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"
            repolens plugins install all --yes
      - run:
          name: Review
          command: |
            repolens review --path . --out ./reports --format both --sarif \
              --ci --scanners auto --fail-on HIGH --require-scanners
      - store_artifacts:
          path: reports
workflows:
  security:
    jobs:
      - repolens
```

Store API keys as CircleCI **project** or **context** environment variables — never commit them.

### GitLab CI

```yaml
repolens:
  image: python:3.12-slim
  stage: test
  variables:
    PIP_DISABLE_PIP_VERSION_CHECK: "1"
  before_script:
    - pip install -U pip
    - pip install "repolens-audit[scanners]==1.3.1"
    # Fallback (unreleased tip): pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"
    - repolens plugins install all --yes
  script:
    - |
      repolens review --path . --out ./reports --format both --sarif \
        --ci --scanners auto --fail-on HIGH --require-scanners
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 14 days
```

Use GitLab **CI/CD variables** (masked/protected) for LLM keys. `artifacts: when: always` keeps reports even when `--fail-on` fails the job.

### Azure DevOps (stretch)

Nice-to-have only — not a Phase 7 exit criterion:

```yaml
# azure-pipelines.yml (sketch)
pool:
  vmImage: ubuntu-latest
steps:
  - task: UsePythonVersion@0
    inputs:
      versionSpec: "3.12"
  - script: |
      pip install "repolens-audit[scanners]==1.3.1"
      # Fallback (unreleased tip): pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"
      repolens plugins install all --yes
      repolens review --path . --out ./reports --format both --sarif \
        --ci --scanners auto --fail-on HIGH --require-scanners
    displayName: RepoLens
    env:
      OPENAI_API_KEY: $(OPENAI_API_KEY)
  - task: PublishBuildArtifacts@1
    inputs:
      PathtoPublish: reports
      ArtifactName: repolens-reports
    condition: always
```

### Email notification

RepoLens does **not** run an SMTP server. Attach `reports/gate_review_report_*.md` (and optionally JSON) via:

- Jenkins `emailext` / Email Extension (see comment in Jenkinsfile above)
- GitLab/CircleCI email integrations or a post-job script to your corporate relay
- Forge “notify on failure” with a link to the archived artifact

### Slack / Teams webhook (summary only)

Post **counts + artifact URL** only — never code excerpts, secrets, or full finding bodies.

```bash
# After a successful artifact upload, with REPORTS_DIR=reports and WEBHOOK_URL set.
# Notification failure must not override the RepoLens gate exit code — run this in a
# separate step that is allowed to warn, or catch errors as below.
python3 - <<'PY'
import json, os, sys, urllib.error, urllib.request
from pathlib import Path

reports = Path(os.environ.get("REPORTS_DIR", "reports"))
# Exclude *.sarif.json (same rule as pr_summary / explain report discovery)
candidates = sorted(
    p for p in reports.glob("*.json") if not p.name.endswith(".sarif.json")
)
if not candidates:
    raise SystemExit("no FindingReport JSON under reports/")
data = json.loads(candidates[-1].read_text(encoding="utf-8"))
# Prefer explicit schema fields; missing keys → 0 / unknown rather than None%
summary = data.get("summary") or {}
conf = data.get("confidence")
conf_s = f"{conf}%" if isinstance(conf, int) else "n/a"
payload = {
    "text": (
        f"RepoLens gate {conf_s} — "
        f"Critical {summary.get('critical', 0)} · "
        f"High {summary.get('high', 0)} · "
        f"Medium {summary.get('medium', 0)} · "
        f"Low {summary.get('low', 0)}. "
        f"Artifacts: {os.environ.get('ARTIFACT_URL', '(see CI artifacts)')}"
    )
}
webhook = os.environ.get("WEBHOOK_URL")
if not webhook:
    print("WEBHOOK_URL unset; skipping notify", file=sys.stderr)
    raise SystemExit(0)
req = urllib.request.Request(
    webhook,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        if getattr(resp, "status", 200) >= 400:
            print(f"webhook HTTP {resp.status}; continuing", file=sys.stderr)
except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
    # Soft-fail: do not conflate chat outage with the security gate
    print(f"webhook notify failed: {exc}; continuing", file=sys.stderr)
    raise SystemExit(0)
PY
```

### Dashboard ingest (DefectDojo / custom)

Use `--format json|both` and ingest `FindingReport` JSON (and/or anchored SARIF) into your ASPM / DefectDojo / internal portal. Schema lives in the product (`src/repolens/schema.py`). RepoLens does **not** host a multi-tenant dashboard in Phase 7.

### Forge push protection vs RepoLens

| Layer | Role |
|-------|------|
| **GitHub / GitLab secret push protection** (and similar) | Blocks **pre-receive** commits that contain known secrets |
| **RepoLens** | Audits **landed / PR** code with scanners + optional LLM; fails the **CI job** via `--fail-on` |

Use both: forge push protection stops secret leaks at the gate; RepoLens reviews what already reached the branch or merge request. RepoLens is **not** a pre-receive server.

## Related

- [scanners.md](./scanners.md)  
- [setup-ai-and-scanners.md](./setup-ai-and-scanners.md)  
- [publishing.md](./publishing.md) — PyPI releases for `install-from: pypi`  
- [faq.md](./faq.md) — *Corporate CI/CD & delivery*  

