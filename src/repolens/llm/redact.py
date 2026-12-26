"""Mask secrets in a prompt before it leaves the machine for a hosted model.

Three kinds of text are masked: values Gitleaks matched in this review,
private-key blocks, and values in ``.env`` files. A local endpoint (Ollama or an
OpenAI-compatible server on localhost) receives the prompt unchanged.
Secret values live only in memory for one review. They are never logged.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import urlparse

from repolens.config import ModelConfig

MARKER = "[REDACTED_BY_REPOLENS]"
# Shorter values are too likely to be ordinary words or numbers in code.
MIN_SECRET_CHARS = 8

_LOCAL_PROVIDERS = frozenset({"ollama", "openai_compatible"})
# Loopback only. A `.local` name can be another machine on the network.
_REDACT_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1"})
_ENV_TEMPLATE_SUFFIXES = frozenset({"example", "sample", "template", "dist"})
_PRIVATE_KEY = re.compile(
    r"(?P<begin>-----BEGIN (?P<kind>[A-Z0-9 ]*?)PRIVATE KEY-----)"
    r".*?"
    r"(?P<end>-----END (?P=kind)PRIVATE KEY-----)",
    re.DOTALL,
)
_FILE_HEADING = re.compile(r"^#{3,4} (?P<path>\S+) \(priority band \d+\)$")
_ENV_ASSIGNMENT = re.compile(
    r"^(?P<key>\s*(?:export\s+)?[A-Za-z_][A-Za-z0-9_]*\s*=\s*)(?P<value>.*\S)\s*$"
)

_log = logging.getLogger(__name__)


@dataclass
class RedactionScope:
    secrets: frozenset[str]
    masked: int = 0


_scope: ContextVar[RedactionScope | None] = ContextVar("repolens_redaction", default=None)


@contextmanager
def redaction_scope(secrets: Iterable[str] | None) -> Iterator[RedactionScope]:
    """Known secret values for one review, plus a tally of masked spans."""
    kept = frozenset(
        value for value in (secrets or []) if len(value.strip()) >= MIN_SECRET_CHARS
    )
    scope = RedactionScope(secrets=kept)
    token = _scope.set(scope)
    try:
        yield scope
    finally:
        _scope.reset(token)


def is_local_endpoint(model_cfg: ModelConfig) -> bool:
    if model_cfg.provider not in _LOCAL_PROVIDERS:
        return False
    from repolens.llm.setup import default_base_url

    base = model_cfg.base_url or default_base_url(model_cfg.provider) or ""
    if "://" not in base:
        base = f"http://{base}"
    host = (urlparse(base).hostname or "").lower().rstrip(".")
    return host in _REDACT_LOCAL_HOSTS


def _mask_known(text: str, secrets: frozenset[str]) -> tuple[str, int]:
    usable = sorted(
        (value for value in secrets if len(value.strip()) >= MIN_SECRET_CHARS),
        key=len,
        reverse=True,
    )
    if not usable:
        return text, 0
    pattern = re.compile("|".join(re.escape(value) for value in usable))
    return pattern.subn(MARKER, text)


def _mask_private_keys(text: str) -> tuple[str, int]:
    return _PRIVATE_KEY.subn(
        lambda match: f"{match.group('begin')}\n{MARKER}\n{match.group('end')}", text
    )


def _is_env_file(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    if name == ".env":
        return True
    if not name.startswith(".env."):
        return False
    return name.rsplit(".", 1)[-1] not in _ENV_TEMPLATE_SUFFIXES


def _mask_env_values(text: str) -> tuple[str, int]:
    lines = text.split("\n")
    in_env = False
    count = 0
    for index, line in enumerate(lines):
        heading = _FILE_HEADING.match(line)
        if heading is not None:
            in_env = _is_env_file(heading.group("path"))
            continue
        if line.startswith("## "):
            in_env = False
            continue
        if not in_env:
            continue
        assignment = _ENV_ASSIGNMENT.match(line)
        if assignment is None or assignment.group("value") == MARKER:
            continue
        lines[index] = assignment.group("key") + MARKER
        count += 1
    return "\n".join(lines), count


def redact_text(text: str, secrets: Iterable[str]) -> tuple[str, int]:
    """Masked text and the number of spans replaced."""
    text, known = _mask_known(text, frozenset(secrets))
    text, keys = _mask_private_keys(text)
    text, env = _mask_env_values(text)
    return text, known + keys + env


def redact_for_provider(prompt: str, model_cfg: ModelConfig) -> str:
    """The prompt as it may leave the machine for ``model_cfg``."""
    if is_local_endpoint(model_cfg):
        return prompt
    scope = _scope.get()
    text, count = redact_text(prompt, scope.secrets if scope is not None else frozenset())
    if count:
        if scope is not None:
            scope.masked += count
        _log.info("Masked %d secret span(s) before sending to %s", count, model_cfg.provider)
    return text
