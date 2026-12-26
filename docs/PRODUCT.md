# RepoLens product principles

RepoLens is a local command-line review of one repository. It reports security, reliability, and architecture before a change ships.

## Who it is for

A person who will run the tool, and a person who will only read the report. The plain-language page is [for-everyone.md](./for-everyone.md).

## What a good review does

- Runs scanners and Fast Brain without a model. Those findings can fail the gate.
- Asks a model for Security, Reliability, and Architecture only when a model is configured.
- Separates confirmed findings from AI suggestions. An AI suggestion does not fail the gate.
- Counts checklist questions as answered or unanswered. That count is review completeness, not a safety score.
- Writes Markdown, and JSON or HTML when asked. The terminal summary uses the same counts as the report.

## What it is not

- Not a hosted dashboard.
- Not a penetration test, and not a certification.
- Not a replacement for the project's own tests or CI.
- Not a coding agent. It reviews. It does not edit the tree under review.

## Defaults that stay fixed until a release says otherwise

- The command is `repolens`.
- The scanner catalog is Gitleaks, Semgrep, OSV, Trivy, and Checkov. Other tools enter only as imported SARIF.
- Exit codes are 0 success, 1 gate failure, 2 bad input, 3 the review could not finish, 4 model or provider error.
- Report `schemaVersion` stays `1.0` unless a release changes it.
