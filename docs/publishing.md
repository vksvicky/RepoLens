# Publishing RepoLens to PyPI

**Do not tag a release until you have dogfooded locally** (see [Pre-publish dogfood](#pre-publish-dogfood)) and completed Trusted Publisher setup below.

**PyPI distribution name:** `repolens-audit` (CLI and import package remain `repolens`).  
Plain `repolens` / `repo-lens` are blocked by PyPI name-similarity against existing projects.

## Install paths

```bash
# Preferred (PyPI) — CLI entry point is still `repolens`
pip install "repolens-audit[scanners]==1.3.1"

# From git (unreleased tip / contributors)
pip install "repolens-audit[scanners] @ git+https://github.com/vksvicky/RepoLens.git@main"

# Editable clone
pip install -e ".[dev]"
```

## Release workflow (automated)

Tag a version matching `pyproject.toml` (e.g. `v1.3.1`) and push the tag. Do not move `v1.3.0`, `v1.2.0`, `v1.1.1`, `v1.1.0`, or `v1.0.0`.  
[`.github/workflows/publish.yml`](../.github/workflows/publish.yml) builds the sdist/wheel and uploads via **Trusted Publishing** (OIDC). No long-lived PyPI API token in GitHub secrets.

The same `v*` tag also triggers [`.github/workflows/publish-ghcr.yml`](../.github/workflows/publish-ghcr.yml), which builds the slim multi-arch image and pushes `ghcr.io/<owner>/repolens` (semver + `latest` for non-prerelease). Uses `GITHUB_TOKEN` only — no registry password in secrets. Details: [docker.md](./docker.md).

The PyPI publish Action is **pinned to a commit SHA**. Do not switch back to floating tags for that action.

---

## One-time Trusted Publisher setup (UI)

Do these **once** before the first `v*` tag publish.

### A. GitHub environment `pypi`

1. Open **[Repo settings → Environments](https://github.com/vksvicky/RepoLens/settings/environments)**  
2. Click **New environment**  
3. Name it exactly: `pypi` (must match the workflow `environment: pypi`)  
4. Save. Optional: add required reviewers for production later; for alpha you can leave it open.

### B. PyPI pending publisher

1. Log in at [pypi.org](https://pypi.org/) (create an account if needed; enable 2FA).  
2. Open **[Publishing](https://pypi.org/manage/account/publishing/)** (Account settings → Publishing).  
3. Under **Add a new pending publisher** → **GitHub**, fill in:

   | Field | Value |
   |-------|--------|
   | PyPI Project Name | `repolens-audit` |
   | Owner | `vksvicky` |
   | Repository name | `RepoLens` |
   | Workflow name | `publish.yml` |
   | Environment name | `pypi` |

4. Submit. Status should show **Pending** until the first successful tag-triggered upload.

> Pending publishers register the project name. The first green Publish workflow creates the project and activates the trust relationship.

### C. Optional: TestPyPI first

Same form on [test.pypi.org publishing](https://test.pypi.org/manage/account/publishing/) if you want a dry-run. That needs a separate workflow or a temporary `repository-url` on the publish Action — not configured by default. Prefer local dogfood (below) + prod Trusted Publisher for the first alpha.

### D. Tag a release (only after dogfood)

The first tag was `v0.1.0a1`. `v1.3.0`, `v1.2.0`, `v1.1.1`, and `v1.0.0` are already published. Tag `v1.1.0` was pushed and the PyPI job failed. Do not move `v1.3.0`, `v1.2.0`, `v1.1.1`, `v1.1.0`, or `v1.0.0`. The version in `pyproject.toml` for this release is `1.3.1`. Tag that version only after this tree has no confirmed critical and no confirmed high:

```bash
# On main, clean working tree, version already 1.3.1 in pyproject.toml
git tag v1.3.1
git push origin v1.3.1
```

1. Watch **Actions → Publish** for the tag.  
2. Confirm https://pypi.org/project/repolens-audit/  
3. Smoke: `pip install "repolens-audit==1.3.1" && repolens version`

---

## Pre-publish dogfood

Run these on **this repo** (or another of yours) before tagging.

**Install / activate the venv for your OS** (macOS, Linux, Windows PowerShell): see **[try-on-your-repo.md](./try-on-your-repo.md)**. Then, from the RepoLens clone with the venv active:

```bash
pip install -e ".[dev]"

# 1) Version + inventory
repolens version
repolens review --path . --out ./reports-dogfood --dry-run

# 2) Plugins (macOS/Linux; Windows: not pinned — see scanners.md)
repolens plugins status
repolens plugins install all --yes
repolens plugins status

# 3) Scanners-only (no LLM key required; skip if plugins unavailable)
repolens review --path . --out ./reports-dogfood --scanners-only --fail-on ""

# 4) CI argv assembly (what the GitHub Action uses)
python - <<'PY'
from repolens.ci_args import BuildReviewArgv, build_review_argv
print(build_review_argv(BuildReviewArgv(run="dry-run", fail_on="")))
print(build_review_argv(BuildReviewArgv(run="auto", has_key=False, fail_on="")))
PY

# 5) Optional: full LLM review if you have a key / Ollama configured
# repolens review --path . --out ./reports-dogfood --scanners auto
```

On Windows PowerShell, use the same `repolens …` commands after `.\.venv\Scripts\Activate.ps1`. For step 4, run `python -c "from repolens.ci_args import BuildReviewArgv, build_review_argv; print(build_review_argv(BuildReviewArgv(run='dry-run', fail_on='')))"`.

**Pass criteria**

| Check | Expect |
|-------|--------|
| Dry-run | Exit 0; Markdown under `reports-dogfood/` |
| Plugins install | gitleaks + osv (and semgrep via pip) available or clear install errors |
| Scanners-only | Exit 0 (or 1 only if you set `--fail-on` and findings exist); report has **Automated scanners** |
| `ci_args` | Prints sensible `repolens …` argv lists |
| pytest / ruff | `pytest -q` and `ruff check src tests` green |

Also exercise the Action on GitHub (workflow_dispatch on [repolens-example.yml](../.github/workflows/repolens-example.yml)) after pushing — `run: dry-run` should stay green without API keys.

---

## Version checklist

- [x] Pre-publish dogfood passed (above)  
- [x] GitHub environment `pypi` exists  
- [x] PyPI pending publisher saved for `repolens-audit` / `publish.yml` / `pypi`  
- [x] Version in `pyproject.toml` + `src/repolens/__init__.py` matches the tag  
- [x] [CHANGELOG.md](./CHANGELOG.md) updated  
- [x] Tag `v0.1.5` and `git push origin v0.1.5`  
- [x] Publish workflow green; package visible on PyPI  
- [x] `pip install "repolens-audit==0.1.5"` smoke test (`repolens version` works)  
- [x] Document Action pin: `uses: vksvicky/RepoLens@v0.1.5` (or `@main` while iterating)
- [x] Tag `v0.1.6` and `git push origin v0.1.6`
- [x] Publish workflow green for `v0.1.6`; package visible on PyPI
- [x] `pip install "repolens-audit==0.1.6"` smoke test (`repolens version` works)
- [x] Tag `v0.1.6.post1` and `git push origin v0.1.6.post1`
- [x] Publish workflow green for `v0.1.6.post1`; package visible on PyPI
- [x] `pip install "repolens-audit==0.1.6.post1"` smoke test (`repolens version` works)
- [x] One selfdog on the `1.0.0` commit has no critical and no high
- [x] Tag `v1.0.0` and `git push origin v1.0.0`
- [x] Publish workflow green for `v1.0.0`; package visible on PyPI
- [x] `pip install "repolens-audit==1.0.0"` smoke test (`repolens version` works)
- [x] One selfdog before `1.1.0` has no critical and no high. The 2026-11-19 run was 0 critical and 0 high. The medium file-size finding is fixed on this tag
- [x] Tag `v1.1.0` and `git push origin v1.1.0`
- [ ] Publish workflow green for `v1.1.0`; package visible on PyPI
- [ ] `pip install "repolens-audit==1.1.0"` smoke test (`repolens version` works)
- [x] `v1.1.0` publish failed on rendered help. `1.1.1` checks the registered flag instead. The 2026-11-19 selfdog still had no critical and no high
- [x] Tag `v1.1.1` and `git push origin v1.1.1`
- [x] Publish workflow green for `v1.1.1`; package visible on PyPI
- [x] `pip install "repolens-audit==1.1.1"` smoke test (`repolens version` works)
- [x] Tag `v1.2.0` and `git push origin v1.2.0`
- [x] Publish workflow green for `v1.2.0`; package visible on PyPI
- [x] `pip install "repolens-audit==1.2.0"` smoke test (`repolens version` works)
- [x] One selfdog before `1.3.0` has no confirmed critical and no confirmed high. The 2026-12-07 run passed the gate with 0 confirmed items
- [x] Tag `v1.3.0` and `git push origin v1.3.0`
- [x] Publish workflow green for `v1.3.0`; package visible on PyPI
- [x] `pip install "repolens-audit==1.3.0"` smoke test (`repolens version` works)
- [x] Scanners-only on `1.3.1` has no confirmed critical and no confirmed high. The 2026-12-07 run after the split passed with 0 blockers
- [x] Tag `v1.3.1` and `git push origin v1.3.1`
- [x] Publish workflow green for `v1.3.1`; package visible on PyPI
- [x] `pip install "repolens-audit==1.3.1"` smoke test (`repolens version` works)

## GitHub Marketplace

The listing uses the existing root [`action.yml`](../action.yml). Do not rewrite it for a listing.

1. The repository is public and `action.yml` is on the default branch.
2. Open [Publish a GitHub Action](https://github.com/marketplace/actions/new) for this repository.
3. The form reads the name, description, and inputs from `action.yml`.
4. Choose a category, add the branding icon, and publish the listing.

This checkout records those steps and does not publish the listing.

## MCP registry

[`server.json`](../server.json) names the existing server `io.github.vksvicky/repolens`. The package is `repolens-audit` at `1.3.1` on `https://pypi.org`. The transport is stdio. There is no remote URL. The command is the entry point that already ships:

```bash
uvx --from 'repolens-audit[mcp]==1.3.1' repolens-mcp
```

The README carries `mcp-name: io.github.vksvicky/repolens` so a later publish can prove the package. This checkout records the entry and does not publish the registry entry.

## Related

- [ci.md](./ci.md) — GitHub Action  
- [scanners.md](./scanners.md) — plugins / Semgrep config  
- [phases.md](./phases.md)  
