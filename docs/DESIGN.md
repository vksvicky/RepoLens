# RepoLens design principles

## Shape

RepoLens is a CLI. There is no server the user must run, and no account on a RepoLens service.

A review has three lanes:

| Lane | Uses a model | Typical time |
|---|---|---|
| Scanners | No | Seconds to a few minutes |
| Fast Brain | No | Seconds |
| Slow Brain | Yes | Minutes to hours on a local model |

## Report

- The gate depends on scanners and Fast Brain. The AI audit is scored separately and never changes the gate verdict.
- Each area is shown as checks done, confirmed findings, AI suggestions, and unanswered questions.
- A band score that falls because questions were unanswered is not the headline. The checks-done count is.
- Provenance records the command that ran, including the flags that actually applied.

## Model calls

- Local Ollama, and `openai_compatible` on a local host, keep the pack on the machine.
- A hosted provider receives a pack after secret spans are replaced with `[REDACTED_BY_REPOLENS]`.
- One model call at a time for a local model, across RepoLens processes.
- A saved pass is reused only when the packed files, model, and prompt still match.

## Project files

- `repolens init` writes the user model config. A later run asks before overwrite.
- `repolens setup` writes project skip paths and reports missing `PRODUCT.md`, `DESIGN.md`, and `THREAT_MODEL.md`.
- A `.repolens.toml` in the tree under review cannot choose the model endpoint unless `--trust-project-config` is set.

## Changes

Production behaviour changes start with a failing test. User-visible command or report changes update the changelog and the page a reader opens for that command.
