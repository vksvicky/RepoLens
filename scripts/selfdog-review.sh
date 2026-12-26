#!/usr/bin/env bash
# Full combined review, then one HTML file for that run.
#
#   ./scripts/selfdog-review.sh
#   ./scripts/selfdog-review.sh init --provider ollama
#   ./scripts/selfdog-review.sh setup
#   ./scripts/selfdog-review.sh full
#   ./scripts/selfdog-review.sh html reports/selfdog-deep/gate_review_report_review_YYYY-MM-DD_HHMM.md
#   TARGET=/path/to/other/tree ./scripts/selfdog-review.sh
#   ./scripts/selfdog-review.sh --dry-run
#
# Reviews this checkout and writes reports/selfdog-deep here. When TARGET is
# another tree, the review reads that tree and writes TARGET/reports there.
# The dev install may point at another checkout. PYTHONPATH keeps this
# checkout's src first. full reviews Security, Reliability, and Architecture
# on the git change set. whole sends the whole tree and can take an hour or more.
# Extra flags are added at the end of the review. --timeout 7200 is the
# longest one model pass may run on whole. --dry-run counts files and does not write HTML.
set -euo pipefail
# Copy first. Bash reads this file as it runs, so a later edit splices a long review.
if [[ -z "${SELFDOG_COPY:-}" ]]; then
  repo="$(cd "$(dirname "$0")/.." && pwd)"
  copy="$(mktemp "${TMPDIR:-/tmp}/selfdog-review.XXXXXX")"
  cp "$0" "$copy"
  chmod +x "$copy"
  export SELFDOG_COPY=1
  export SELFDOG_REPO="$repo"
  exec bash "$copy" "$@"
fi
trap 'rm -f "$0"' EXIT
cd "${SELFDOG_REPO:-$(cd "$(dirname "$0")/.." && pwd)}"

review_path="${TARGET:-.}"
repo_abs="$(pwd -P)"
review_abs="$(cd "$review_path" && pwd -P)"
if [[ "$review_abs" == "$repo_abs" ]]; then
  out_dir="reports/selfdog-deep"
else
  out_dir="$review_abs/reports"
fi
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"

if [[ -x .venv/bin/repolens ]]; then
  REPOLENS=(.venv/bin/repolens)
else
  common="$(cd "$(git rev-parse --git-common-dir)" && pwd)"
  shared="$(cd "$common/.." && pwd)/.venv/bin/repolens"
  if [[ -x "$shared" ]]; then
    REPOLENS=("$shared")
  else
    REPOLENS=(repolens)
  fi
fi

show_menu() {
  cat <<'EOF'
RepoLens selfdog

  init [--provider …]
     Write the user model config. A model review does this first when the config is missing.
     repolens init --provider ollama --model qwen2.5-coder:32b

  setup
     Write .repolens.toml skip paths for the tree under review.
     repolens setup --path "$TARGET"

  1  full
     Security, Reliability, and Architecture. The model sees the git change set.
     Init runs if the user config is missing. Setup writes skip paths first. Scanners honor that list. With no change set, the model sees the whole tree.
     repolens review --path "$TARGET" --out reports/selfdog-deep --full-audit --deep --git-diff auto --scanners gitleaks,semgrep,osv,trivy,checkov --model qwen2.5-coder:32b --timeout 1800

  2  html [report.md]
     HTML only, for a report you already have. Omit the file to use the newest run in reports/selfdog-deep.
     repolens export <report.md> --report-html <report.html>

  3  changed
     Security only, on the git change set. Reliability and Architecture are not sent to the model.
     Init runs if the user config is missing. Setup writes skip paths first. Scanners honor that list.
     repolens review --path "$TARGET" --out reports/selfdog-deep --full-audit --deep --deep-passes 1 --git-diff auto --scanners gitleaks,semgrep,osv,trivy,checkov --model qwen2.5-coder:32b --timeout 1800

  4  short
     Security only. Markdown and JSON. No scanners unless you add them.
     Init runs if the user config is missing. Setup writes skip paths first.
     repolens review --path "$TARGET" --out reports/selfdog-deep --full-audit --deep --deep-passes 1 --model qwen2.5-coder:32b --timeout 3600 --format both

  5  fast
     Scanners and measurements only. No model.
     Setup writes skip paths first.
     repolens review --path "$TARGET" --out reports/selfdog-deep --scanners-only --scanners gitleaks,semgrep,osv,trivy,checkov --sarif

  6  explain [report.md]
     HTML for that report, plus an explanation of each issue taken from the report itself. No model.
     repolens export <report.md> --report-html <report.html> --explain

  7  whole
     Security, Reliability, and Architecture on the whole tree, then HTML. Often an hour or more.
     Init runs if the user config is missing. Setup writes skip paths first.
     repolens review --path "$TARGET" --out reports/selfdog-deep --full --full-audit --deep --scanners gitleaks,semgrep,osv,trivy,checkov --model qwen2.5-coder:32b --timeout 7200

Choice [1-7], init, or setup:
TARGET sets the tree under review. This checkout's report stays in reports/selfdog-deep. Another tree's report is written to that tree's reports folder.
--dry-run counts files and does not write HTML. Extra flags after a choice are added to that review.
--import-sarif merges a SARIF file. Recipes for Nuclei, ZAP, ast-grep, and KICS are in docs/ci.md. RepoLens does not run those tools.
--changed-only with --fail-on gates only files in the git change-set. Other findings stay in the report.
The repository map is repolens graph map. A review does not write that map.
repolens badge writes the packaged pill. It does not use the network.
repolens export --due-diligence adds secret, CVE, IaC, and cycle lists. A missing list is named.
repolens tui lists P1, P2, and P3. Opening it does not change exit code 1. On Windows it exits 2.
EOF
}

ask_choice() {
  local picked=""
  while true; do
    read -r -p "Choice [1-7], init, or setup: " picked
    case "$picked" in
      1|full) choice="full"; return ;;
      2|html) choice="html"; return ;;
      3|changed) choice="changed"; return ;;
      4|short) choice="short"; return ;;
      5|fast) choice="fast"; return ;;
      6|explain) choice="explain"; return ;;
      7|whole) choice="whole"; return ;;
      init|setup) choice="$picked"; return ;;
      q|quit) exit 0 ;;
      *) echo "Enter 1, 2, 3, 4, 5, 6, 7, init, or setup." ;;
    esac
  done
}

latest_report() {
  local latest="" f
  shopt -s nullglob
  for f in "$out_dir"/gate_review_report_*.json; do
    [[ "$f" == *.sarif.json ]] && continue
    if [[ -z "$latest" || "$f" > "$latest" ]]; then
      latest=$f
    fi
  done
  shopt -u nullglob
  printf '%s\n' "$latest"
}

write_html() {
  local report="$1" dest="$1" mode="${2:-}"
  dest="${dest%.json}"
  dest="${dest%.md}.html"
  if [[ "$mode" == "explain" ]]; then
    "${REPOLENS[@]}" export "$report" --report-html "$dest" --explain
  else
    "${REPOLENS[@]}" export "$report" --report-html "$dest"
  fi
}

choice=""
if [[ $# -eq 0 ]]; then
  show_menu
  if [[ -t 0 ]]; then
    ask_choice
  else
    exit 0
  fi
else
  case "$1" in
    menu|--menu|--help|-h)
      show_menu
      if [[ -t 0 ]]; then
        ask_choice
        shift
      else
        exit 0
      fi
      ;;
    full|html|changed|short|fast|explain|whole|init|setup)
      choice="$1"
      shift
      ;;
    -*) choice="full" ;;
    *)
      echo "Unknown choice: $1" >&2
      show_menu
      exit 2
      ;;
  esac
fi

user_config="${XDG_CONFIG_HOME:-$HOME/.config}/repolens/config.toml"

if [[ "$choice" == "init" ]]; then
  if [[ "${SELFDOG_PLAN:-}" == "1" ]]; then
    printf '%s\n' init "$@"
    exit 0
  fi
  set +e
  "${REPOLENS[@]}" init "$@"
  exit $?
fi

if [[ "$choice" == "setup" ]]; then
  if [[ "${SELFDOG_PLAN:-}" == "1" ]]; then
    printf '%s\n' setup --path "$review_path"
    exit 0
  fi
  set +e
  "${REPOLENS[@]}" setup --path "$review_path"
  exit $?
fi

if [[ "$choice" == "html" || "$choice" == "explain" ]]; then
  report=""
  if [[ $# -gt 0 && "$1" != -* ]]; then
    report="$1"
    shift
  fi
  if [[ $# -gt 0 ]]; then
    echo "That choice takes only the report file." >&2
    exit 2
  fi
  if [[ -z "$report" ]]; then
    report="$(latest_report)"
  fi
  if [[ -z "$report" ]]; then
    echo "No gate_review_report_*.json under $out_dir" >&2
    exit 2
  fi
  write_html "$report" "$choice"
  exit 0
fi

case "$choice" in
  full|changed|short|fast|whole) ;;
  *)
    echo "Unknown choice: $choice" >&2
    show_menu
    exit 2
    ;;
esac

dry=0
for arg in "$@"; do
  if [[ "$arg" == "--dry-run" ]]; then
    dry=1
  fi
done

change_set_ready() {
  local py="python3"
  if [[ -x .venv/bin/python3 ]]; then
    py=".venv/bin/python3"
  fi
  SELFDOG_REVIEW_PATH="$review_path" "$py" - <<'PY'
from pathlib import Path
import os
from repolens.changeset import list_git_changed_paths
from repolens.git_refs import resolve_diff_base
root = Path(os.environ["SELFDOG_REVIEW_PATH"]).resolve()
base = resolve_diff_base(cli_base=None, cwd=root)
paths = list_git_changed_paths(root, base, include_dirty=True)
print("yes" if paths else "no")
PY
}

args=(review --path "$review_path" --out "$out_dir")
scanners=(--scanners gitleaks,semgrep,osv,trivy,checkov)
case "$choice" in
  full)
    if [[ "$(change_set_ready)" == "yes" ]]; then
      args+=(--full-audit --deep --git-diff auto "${scanners[@]}")
      args+=(--model qwen2.5-coder:32b --timeout 1800)
    else
      args+=(--full --full-audit --deep "${scanners[@]}")
      args+=(--model qwen2.5-coder:32b --timeout 7200)
    fi
    ;;
  whole)
    args+=(--full --full-audit --deep "${scanners[@]}")
    args+=(--model qwen2.5-coder:32b --timeout 7200)
    ;;
  changed)
    args+=(--full-audit --deep --deep-passes 1 --git-diff auto "${scanners[@]}")
    args+=(--model qwen2.5-coder:32b --timeout 1800)
    ;;
  short)
    args+=(--full-audit --deep --deep-passes 1)
    args+=(--model qwen2.5-coder:32b --timeout 3600 --format both)
    ;;
  fast)
    args+=(--scanners-only "${scanners[@]}" --sarif)
    ;;
esac

need_init=0
if [[ "$choice" != "fast" && "$dry" -eq 0 && ! -f "$user_config" ]]; then
  need_init=1
fi

if [[ "${SELFDOG_PLAN:-}" == "1" ]]; then
  if [[ "$need_init" -eq 1 ]]; then
    printf '%s\n' init --provider ollama --model qwen2.5-coder:32b
  fi
  if [[ "$dry" -eq 0 ]]; then
    printf '%s\n' setup --path "$review_path"
  fi
  printf '%s\n' "${args[@]}"
  exit 0
fi

if [[ "$need_init" -eq 1 ]]; then
  set +e
  "${REPOLENS[@]}" init --provider ollama --model qwen2.5-coder:32b
  init_status=$?
  set -e
  if [[ "$init_status" -ne 0 ]]; then
    exit "$init_status"
  fi
fi

if [[ "$dry" -eq 0 ]]; then
  set +e
  "${REPOLENS[@]}" setup --path "$review_path"
  setup_status=$?
  set -e
  if [[ "$setup_status" -ne 0 ]]; then
    exit "$setup_status"
  fi
fi

set +e
"${REPOLENS[@]}" "${args[@]}" "$@"
status=$?
set -e
if [[ "$status" -eq 2 || "$dry" -eq 1 ]]; then
  exit "$status"
fi
report="$(latest_report)"
if [[ -z "$report" ]]; then
  echo "Review finished and left no gate report to export." >&2
  exit "$status"
fi
set +e
write_html "$report"
html_status=$?
set -e
if [[ "$status" -ne 0 ]]; then
  exit "$status"
fi
exit "$html_status"
