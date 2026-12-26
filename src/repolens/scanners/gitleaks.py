"""gitleaks secrets adapter.

Working-tree scan uses ``--no-git``. A second pass, only inside a git
checkout, scans commit history and files those hits separately from the
``.gitignore`` heuristic.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from repolens.scanners.base import ScannerResult, resolve_binary
from repolens.schema import Issue, ScannerRun, Severity

_HISTORY_CATEGORY = "sec.repo_hygiene_secrets"


def run_gitleaks(root: Path, *, skip_paths: list[str] | None = None) -> ScannerResult:
    binary = resolve_binary("gitleaks")
    if binary is None:
        return ScannerResult(
            run=ScannerRun(tool="gitleaks", status="skipped", detail="not found on PATH or cache")
        )
    tree = _without_skipped(_detect(binary, root, history=False), skip_paths)
    if tree.run.status == "failed":
        return tree
    if not _is_git_checkout(root):
        return tree
    history = _without_skipped(_detect(binary, root, history=True), skip_paths)
    if history.run.status == "failed":
        return ScannerResult(
            run=ScannerRun(
                tool="gitleaks",
                status="ran",
                findingCount=len(tree.issues),
                detail=f"git history scan failed — {history.run.detail}",
            ),
            issues=list(tree.issues),
            secrets=list(tree.secrets),
        )
    issues = [*tree.issues, *history.issues]
    return ScannerResult(
        run=ScannerRun(tool="gitleaks", status="ran", findingCount=len(issues)),
        issues=issues,
        secrets=[*tree.secrets, *history.secrets],
    )


def _without_skipped(result: ScannerResult, skip_paths: list[str] | None) -> ScannerResult:
    """Drop findings under skip paths. Keep secret values so redaction can still mask them."""
    if not skip_paths or result.run.status != "ran":
        return result
    from repolens.path_globs import is_skipped_path

    kept = [issue for issue in result.issues if not is_skipped_path(issue.file, skip_paths)]
    if len(kept) == len(result.issues):
        return result
    return ScannerResult(
        run=result.run.model_copy(update={"findingCount": len(kept)}),
        issues=kept,
        secrets=list(result.secrets),
    )


def _is_git_checkout(root: Path) -> bool:
    return (root / ".git").exists()


def _detect(binary: Path, root: Path, *, history: bool) -> ScannerResult:
    command = [
        str(binary),
        "detect",
        "--source",
        str(root),
        "-f",
        "json",
        "-r",
        "/dev/stdout",
    ]
    # History walks every branch. A working-tree scan passes --no-git.
    command.append("--log-opts=--all" if history else "--no-git")
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        cwd=root,
    )
    # gitleaks exits 1 when secrets are found.
    if completed.returncode not in {0, 1}:
        return ScannerResult(
            run=ScannerRun(
                tool="gitleaks",
                status="failed",
                detail=(completed.stderr or completed.stdout or "gitleaks failed")[:300],
            )
        )
    raw = completed.stdout.strip()
    if not raw:
        return ScannerResult(run=ScannerRun(tool="gitleaks", status="ran", findingCount=0))
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return ScannerResult(
            run=ScannerRun(tool="gitleaks", status="failed", detail="invalid JSON output")
        )
    if not isinstance(data, list):
        data = []
    items = [item for item in data if isinstance(item, dict)]
    issues = [_issue_from_item(item, history=history) for item in items]
    return ScannerResult(
        run=ScannerRun(tool="gitleaks", status="ran", findingCount=len(issues)),
        issues=issues,
        secrets=[str(item["Secret"]) for item in items if item.get("Secret")],
    )


def _history_issue(item: dict, file_path: str, line: int, rule: str, desc: str) -> Issue:
    commit = str(item.get("Commit") or "").strip()
    short = commit[:12]
    where = f" Commit {short}." if short else ""
    return Issue(
        severity=Severity.HIGH,
        priority="P1",
        category=_HISTORY_CATEGORY,
        file=file_path,
        line=max(line, 1),
        title=f"Git history secret: {rule}",
        explanation=(
            f"{desc} Present in git history (committed), separate from "
            f".gitignore hygiene.{where}"
        ),
        impact=(
            "A committed secret stays in clones and forks after the file is deleted. "
            "Anyone with repo access can recover it."
        ),
        recommendedFix=(
            "Rotate the credential. Deleting the file does not remove it from git "
            "history. Load the replacement from a secret manager or environment."
        ),
        codeExample='value = os.environ["SECRET_NAME"]  # do not commit the value',
        fixTiming="immediately",
    )


def _issue_from_item(item: dict, *, history: bool) -> Issue:
    file_path = str(item.get("File") or item.get("file") or "unknown")
    line = int(item.get("StartLine") or item.get("line") or 1)
    rule = str(item.get("RuleID") or item.get("Description") or "secret")
    desc = str(item.get("Description") or rule)
    return (
        _history_issue(item, file_path, line, rule, desc)
        if history
        else Issue(
            severity=Severity.HIGH,
            priority="P1",
            category="gitleaks",
            file=file_path,
            line=max(line, 1),
            title=f"Secret detected: {rule}",
            explanation=desc,
            impact="Credential exposure can enable account takeover or data theft.",
            recommendedFix="Remove the secret, rotate it, and load from a secret manager / env.",
            codeExample='value = os.environ["SECRET_NAME"]  # do not hardcode',
            fixTiming="immediately",
        )
    )
