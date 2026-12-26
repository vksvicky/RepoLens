# RepoLens threat model

This page says what RepoLens protects, and from whom. [SECURITY.md](./SECURITY.md) is the page for reporting a vulnerability in RepoLens itself.

## What we protect

- Source code and secrets in the repository under review.
- The user's model API keys and forge tokens.
- The review report, so it does not become a second copy of those secrets.
- The user's machine: RepoLens reads the tree. It does not execute the code under review as part of a review.

## Who we protect it from

- A cloned repository whose `.repolens.toml` tries to send code to an endpoint the user did not choose, or to read a key the user did not name.
- A hosted model provider, which should not receive raw secrets that Gitleaks already found, private-key blocks, or `.env` values.
- A report, cache, or log that would otherwise store a matched secret.
- An agent instruction file that hides a token, a pipe into a shell, or a request to send `~/.ssh` or `~/.env`.

## How

- Project config is untrusted by default. `model.provider`, `model.base_url`, `model.api_key_env`, and `deep.dspy_program` from that file are ignored unless the user passes `--trust-project-config`.
- API keys stay in the environment. They are not written into reports or git.
- Before a prompt goes to a non-local provider, RepoLens masks matched secrets. Local means `localhost`, `127.0.0.1`, `::1`, or `0.0.0.0`. A `.local` host is treated as remote. `repolens explain` uses the same masking.
- Context files sent to the model are read only when they are regular files inside the repository. A symlink is not followed.
- Matched secret values stay in memory for that masking step. They are not written to the report.
- Skip paths keep editor, vendor, and user-chosen trees out of the review.
- Fast Brain checks agent files and MCP config for secrets, hidden characters, and unsafe instructions.

## What RepoLens does not claim

- A passed gate means no confirmed Critical or High finding on this run. It does not mean the product is secure.
- Redaction depends on Gitleaks, plus the private-key and `.env` patterns. A secret Gitleaks does not recognise can still be sent. Keep secret-bearing paths in `deep.skip_paths` when using a hosted provider.
- Findings about another codebase are for the owner of that codebase. They are not vulnerabilities in RepoLens.
