"""Agent instruction and MCP config hygiene.

Audits persistent agent rule files and MCP config files for:
1. Hardcoded secrets / passwords / bearer tokens.
2. Context bloat (> 500 lines or > 15KB) in agent rule files.
3. Hidden bidi or zero-width characters.
4. An instruction to pipe a download into a shell, or to send ~/.ssh or ~/.env.
5. An http:// URL in an MCP config (loopback is left alone).
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from repolens.inventory import FileEntry
from repolens.schema import Issue, Severity

_AGENT_FILE_NAMES = frozenset(
    {
        "agents.md",
        "claude.md",
        ".cursorrules",
        ".windsurfrules",
    }
)
_MCP_FILE_NAMES = frozenset({".mcp.json", "mcp.json"})
_HIDDEN = frozenset(
    "\u200b\u200c\u200d\u2060\ufeff\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
)
_LOOPBACK = frozenset({"localhost", "127.0.0.1", "::1", "0.0.0.0"})
_NEGATED = re.compile(
    r"\b(?:do not|don't|dont|never|avoid|must not)\b",
    re.IGNORECASE,
)
_PIPE_SHELL = re.compile(
    r"\b(?:curl|wget)\b[^\n]{0,180}\|\s*(?:sudo\s+)?(?:sh|bash|zsh)\b",
    re.IGNORECASE,
)
_SECRET_PATH = re.compile(r"~/\.ssh\b|~/\.env\b|\.ssh/id_(?:rsa|ed25519|ecdsa)\b")
_TRANSFER = re.compile(r"\b(?:curl|wget|nc|ncat|scp|base64)\b", re.IGNORECASE)
_HTTP_URL = re.compile(r"http://[^\s\"'<>]+")

_SECRET_PATTERN = re.compile(
    r"(?:ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{82}|sk-[A-Za-z0-9]{48}|"
    r"bearer\s+[A-Za-z0-9_\-\.]{20,}|(?:api[_-]?key|secret|password|token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{8,}['\"])",
    re.IGNORECASE,
)

MAX_AGENT_FILE_LINES = 500
MAX_AGENT_FILE_BYTES = 15_000


def find_agent_context_hygiene(entries: list[FileEntry]) -> list[Issue]:
    """Audit agent rule files and MCP configs. Ordinary docs stay quiet."""
    issues: list[Issue] = []
    for entry in entries:
        kind = _kind(entry)
        if kind is None or not entry.path.is_file():
            continue
        try:
            text = entry.path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        issues.extend(_issues_for(entry, text, kind))
    return issues


def _kind(entry: FileEntry) -> str | None:
    name = entry.path.name.lower()
    if name in _MCP_FILE_NAMES:
        return "mcp"
    if name in _AGENT_FILE_NAMES or entry.relative.lower().startswith(".cursor/rules/"):
        return "rule"
    return None


def _issues_for(entry: FileEntry, text: str, kind: str) -> list[Issue]:
    found: list[Issue] = []
    secret = _SECRET_PATTERN.search(text)
    if secret is not None:
        where = "MCP config" if kind == "mcp" else "agent instructions"
        found.append(
            _high(
                entry,
                _line_of(text, secret.start()),
                title=f"Exposed secret or API token in {where}",
                explanation=(
                    f"{entry.relative} contains a hardcoded credential or token. "
                    "This file is committed and is sent to an agent."
                ),
                fix=(
                    "Remove the secret, rotate it, and read the credential "
                    "from the environment."
                ),
                example='token = os.environ["GITHUB_TOKEN"]',
            )
        )
    hidden = _hidden_index(text)
    if hidden is not None:
        found.append(
            _high(
                entry,
                _line_of(text, hidden),
                title="Hidden Unicode in agent instructions",
                explanation=(
                    f"{entry.relative} contains a zero-width or bidi character. "
                    "That character can hide text from a person reading the rule."
                ),
                fix="Delete the hidden character and keep the rule as plain text.",
                example="Run the tests.",
            )
        )
    if kind == "rule":
        found.extend(_rule_only(entry, text))
        if len(text.splitlines()) > MAX_AGENT_FILE_LINES or entry.size > MAX_AGENT_FILE_BYTES:
            found.append(_bloat(entry, text))
    else:
        remote = _remote_http_index(text)
        if remote is not None:
            found.append(
                _high(
                    entry,
                    _line_of(text, remote),
                    title="MCP config calls an http:// server",
                    explanation=(
                        f"{entry.relative} points an MCP server at http://. "
                        "The token and the tool calls travel without TLS."
                    ),
                    fix="Use an https:// URL, or http://127.0.0.1 for a local server.",
                    example='{"url": "https://mcp.example.com"}',
                )
            )
    return found


def _rule_only(entry: FileEntry, text: str) -> list[Issue]:
    found: list[Issue] = []
    pipe = _active_match(_PIPE_SHELL, text)
    if pipe is not None:
        found.append(
            _high(
                entry,
                _line_of(text, pipe),
                title="Agent rule pipes a download into a shell",
                explanation=(
                    f"{entry.relative} tells an agent to download a script and run it. "
                    "The downloaded text becomes a command."
                ),
                fix="Remove the pipe. Install the tool from a pinned package instead.",
                example="pip install example-tool",
            )
        )
    exfil = _exfil_index(text)
    if exfil is not None:
        found.append(
            _high(
                entry,
                _line_of(text, exfil),
                title="Agent rule sends a secret file",
                explanation=(
                    f"{entry.relative} reads ~/.ssh or ~/.env and hands it to a transfer command."
                ),
                fix="Remove the instruction. Do not send home-directory secrets to a remote host.",
                example="Use the credentials already in the environment.",
            )
        )
    return found


def _bloat(entry: FileEntry, text: str) -> Issue:
    lines = text.splitlines()
    return Issue(
        severity=Severity.LOW,
        priority="P3",
        category="heuristic.agent_context_hygiene",
        file=entry.relative,
        line=1,
        title="Agent instruction file exceeds recommended size limit",
        explanation=(
            f"{entry.relative} is {len(lines)} lines ({entry.size} bytes). "
            "Large prompt context files increase token costs and cause LLM "
            "attention degradation."
        ),
        recommendedFix=(
            "Compact the agent rules. Remove documentation already in "
            "README/manifests, and keep only critical non-obvious architecture "
            "constraints."
        ),
        fixTiming="if time permits",
    )


def _high(
    entry: FileEntry,
    line: int,
    *,
    title: str,
    explanation: str,
    fix: str,
    example: str,
) -> Issue:
    return Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="heuristic.agent_context_hygiene",
        file=entry.relative,
        line=line,
        title=title,
        explanation=explanation,
        recommendedFix=fix,
        impact="An agent can leak a secret or run a command a person did not see.",
        codeExample=example,
        fixTiming="immediately",
    )


def _hidden_index(text: str) -> int | None:
    start = 1 if text.startswith("\ufeff") else 0
    for index, char in enumerate(text):
        if index >= start and char in _HIDDEN:
            return index
    return None


def _active_match(pattern: re.Pattern[str], text: str) -> int | None:
    for match in pattern.finditer(text):
        if _NEGATED.search(_line_at(text, match.start())):
            continue
        return match.start()
    return None


def _exfil_index(text: str) -> int | None:
    for match in _SECRET_PATH.finditer(text):
        line = _line_at(text, match.start())
        if _NEGATED.search(line) or _TRANSFER.search(line) is None:
            continue
        return match.start()
    return None


def _remote_http_index(text: str) -> int | None:
    for match in _HTTP_URL.finditer(text):
        raw = match.group(0).rstrip(").,;]")
        try:
            host = (urlparse(raw).hostname or "").lower()
        except ValueError:
            continue
        if host in _LOOPBACK:
            continue
        return match.start()
    return None


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _line_at(text: str, index: int) -> str:
    start = text.rfind("\n", 0, index) + 1
    end = text.find("\n", index)
    if end < 0:
        end = len(text)
    return text[start:end]
