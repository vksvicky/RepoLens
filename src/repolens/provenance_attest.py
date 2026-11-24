"""Attestation helpers for ProvenanceBlock (dirty tree, digests, journal tip)."""

from __future__ import annotations

import hashlib
import logging
import shutil
import subprocess
from pathlib import Path

from repolens.pipeline.pass_cache import PROMPT_TEMPLATE_VERSION

_KNOWN_HOSTS = (
    ("github.com", "GitHub"),
    ("bitbucket.org", "Bitbucket"),
    ("gitlab.com", "GitLab"),
    ("dev.azure.com", "Azure DevOps"),
    ("visualstudio.com", "Azure DevOps"),
    ("huggingface.co", "Hugging Face"),
)


def host_label(url: str) -> str:
    """Name the repository host. An unknown host keeps its hostname."""
    lowered = url.strip().lower()
    if lowered.startswith("git@"):
        host = lowered.split("@", 1)[1].split(":", 1)[0]
    else:
        rest = lowered.split("://", 1)[-1]
        host = rest.split("/", 1)[0]
        if "@" in host:
            host = host.rsplit("@", 1)[1]
        host = host.split(":", 1)[0]
    host = host.strip()
    for needle, label in _KNOWN_HOSTS:
        if host == needle or host.endswith(f".{needle}"):
            return label
    return host or "Local git"


def _git_text(root: Path, args: list[str]) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return None
    if completed.returncode != 0:
        return None
    text = (completed.stdout or "").strip()
    return text or None


def _remote_url(root: Path) -> str | None:
    origin = _git_text(root, ["remote", "get-url", "origin"])
    if origin:
        return origin
    names = _git_text(root, ["remote"])
    if not names:
        return None
    name = names.splitlines()[0].strip()
    if not name:
        return None
    return _git_text(root, ["remote", "get-url", name])


def source_label(root: Path) -> str:
    """Local folder, local git, or the host the remote points at."""
    if _git_text(root, ["rev-parse", "--is-inside-work-tree"]) != "true":
        return "Local folder"
    url = _remote_url(root)
    if not url:
        return "Local git"
    return host_label(url)


def source_value(prov) -> str | None:
    """One source line for the summary, the report, and the JSON label."""
    if prov is None:
        return None
    label = prov.sourceLabel
    if not label and prov.reviewedPath:
        path = Path(prov.reviewedPath)
        if path.exists():
            label = source_label(path)
    if not label:
        if prov.gitSha:
            label = "Local git"
        elif prov.reviewedPath:
            label = "Local folder"
        else:
            return None
    if label == "Local folder":
        return "Local folder"
    state = {True: "dirty", False: "clean"}.get(prov.dirtyTree, "unknown")
    branch = f"{prov.gitBranch} " if prov.gitBranch else ""
    sha = (prov.gitSha or "")[:12]
    commit = f"{branch}{sha}".strip() or "no commit"
    return f"{label} · {commit} ({state})"


def git_branch(root: Path) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return None
    if completed.returncode != 0:
        return None
    name = (completed.stdout or "").strip()
    return name or None


def git_dirty_tree(root: Path) -> bool | None:
    try:
        completed = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return None
    if completed.returncode != 0:
        return None
    return bool(completed.stdout.strip())


def scanner_binary_digests(tools: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for tool in tools:
        path = shutil.which(tool)
        if not path:
            continue
        try:
            data = Path(path).read_bytes()
        except OSError:
            continue
        out[tool] = hashlib.sha256(data).hexdigest()[:16]
    return out


def prompt_template_hash() -> str:
    return hashlib.sha256(PROMPT_TEMPLATE_VERSION.encode()).hexdigest()[:16]


def journal_tip_hash(root: Path) -> str | None:
    path = root / ".repolens" / "journal.jsonl"
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return None
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return None
    return hashlib.sha256(lines[-1].encode()).hexdigest()[:16]
