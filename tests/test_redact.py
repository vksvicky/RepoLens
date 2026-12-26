"""Secrets are masked before a pack leaves the machine for a hosted model."""

from __future__ import annotations

import time
from unittest.mock import patch

import pytest

from repolens.config import ModelConfig
from repolens.llm.redact import (
    MARKER,
    is_local_endpoint,
    redact_for_provider,
    redact_text,
    redaction_scope,
)

_AWS = "AKIAIOSFODNN7EXAMPLEKEY"
_HOSTED = ModelConfig(provider="openai", model="gpt-test")


def _section(path: str, body: str) -> str:
    return f"## Source files\n### {path} (priority band 1)\n```\n{body}\n```\n"


# --- Right: known Gitleaks values ---------------------------------------------


def test_a_known_secret_is_replaced_everywhere_and_counted() -> None:
    prompt = _section("app.py", f'KEY = "{_AWS}"\nprint("{_AWS}")')

    text, count = redact_text(prompt, {_AWS})

    assert _AWS not in text
    assert text.count(MARKER) == 2
    assert count == 2
    assert 'print("' in text


def test_the_longer_of_two_overlapping_secrets_is_masked_whole() -> None:
    short = "sk-live-12345678"
    long = short + "abcdefgh"

    text, count = redact_text(f"a={long} b={short}", {short, long})

    assert text == f"a={MARKER} b={MARKER}"
    assert count == 2


def test_a_secret_shorter_than_eight_characters_is_not_masked() -> None:
    text, count = redact_text("enabled = true\npassword = hunter1", {"true", "hunter1"})

    assert count == 0
    assert "true" in text
    assert "hunter1" in text


def test_an_eight_character_secret_is_masked() -> None:
    text, count = redact_text("token = abcd1234", {"abcd1234"})

    assert text == f"token = {MARKER}"
    assert count == 1


def test_no_secrets_and_no_patterns_leaves_the_prompt_unchanged() -> None:
    prompt = _section("app.py", "def add(a, b):\n    return a + b")

    assert redact_text(prompt, set()) == (prompt, 0)


# --- Right: patterns that need no scanner -------------------------------------


def test_a_private_key_block_is_masked_without_gitleaks() -> None:
    pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA\nabc\n-----END RSA PRIVATE KEY-----"
    text, count = redact_text(_section("deploy/key.pem", pem), set())

    assert "MIIEpAIBAAKCAQEA" not in text
    assert "-----BEGIN RSA PRIVATE KEY-----" in text
    assert "-----END RSA PRIVATE KEY-----" in text
    assert MARKER in text
    assert count == 1


def test_a_public_certificate_is_not_masked() -> None:
    cert = "-----BEGIN CERTIFICATE-----\nMIIBszCCAVmg\n-----END CERTIFICATE-----"

    assert redact_text(cert, set()) == (cert, 0)


def test_env_file_values_are_masked_and_keys_and_comments_stay() -> None:
    body = "# database\nDB_URL=postgres://u:p@db/app\nexport API_TOKEN = abc\nEMPTY=\n"

    text, count = redact_text(_section(".env.production", body), set())

    assert "postgres://" not in text
    assert f"DB_URL={MARKER}" in text
    assert f"export API_TOKEN = {MARKER}" in text
    assert "EMPTY=\n" in text
    assert "# database" in text
    assert count == 2


@pytest.mark.parametrize("name", [".env.example", ".env.sample", "config/.env.template"])
def test_env_templates_keep_their_placeholder_values(name: str) -> None:
    section = _section(name, "DB_URL=postgres://localhost/app")

    assert redact_text(section, set()) == (section, 0)


def test_env_masking_stops_at_the_next_file() -> None:
    prompt = _section(".env", "A=secretvalue") + "### app.py (priority band 1)\n```\nB=1\n```\n"

    text, count = redact_text(prompt, set())

    assert f"A={MARKER}" in text
    assert "B=1" in text
    assert count == 1


def test_a_secret_inside_an_env_value_is_counted_once() -> None:
    text, count = redact_text(_section(".env", f"AWS_KEY={_AWS}"), {_AWS})

    assert f"AWS_KEY={MARKER}" in text
    assert count == 1


# --- Inverse: local endpoints are never changed --------------------------------


@pytest.mark.parametrize(
    "cfg",
    [
        ModelConfig(provider="ollama", model="qwen"),
        ModelConfig(provider="ollama", model="qwen", base_url="http://localhost:11434/v1"),
        ModelConfig(provider="openai_compatible", model="m", base_url="http://127.0.0.1:1234/v1"),
    ],
)
def test_local_endpoints_get_the_prompt_unchanged(cfg: ModelConfig) -> None:
    prompt = _section(".env", f"KEY={_AWS}")

    with redaction_scope([_AWS]) as scope:
        assert is_local_endpoint(cfg) is True
        assert redact_for_provider(prompt, cfg) == prompt
    assert scope.masked == 0


@pytest.mark.parametrize(
    "cfg",
    [
        _HOSTED,
        ModelConfig(provider="anthropic", model="claude"),
        ModelConfig(provider="bedrock", model="nova"),
        ModelConfig(provider="ollama", model="qwen", base_url="http://gpu-box.lan:11434/v1"),
        ModelConfig(provider="openai_compatible", model="m", base_url="https://llm.example.com/v1"),
        ModelConfig(provider="openai_compatible", model="m", base_url="http://gpu-box.local:1234/v1"),
        ModelConfig(provider="ollama", model="qwen", base_url="http://mac-mini.local:11434/v1"),
    ],
)
def test_remote_endpoints_get_a_masked_prompt(cfg: ModelConfig) -> None:
    with redaction_scope([_AWS]) as scope:
        assert is_local_endpoint(cfg) is False
        sent = redact_for_provider(f"key={_AWS}", cfg)
    assert sent == f"key={MARKER}"
    assert scope.masked == 1


def test_the_scope_tallies_every_request_and_then_closes() -> None:
    with redaction_scope([_AWS]) as scope:
        redact_for_provider(f"a={_AWS}", _HOSTED)
        redact_for_provider(f"b={_AWS} c={_AWS}", _HOSTED)
    assert scope.masked == 3
    assert redact_for_provider(f"a={_AWS}", _HOSTED) == f"a={_AWS}"


def test_patterns_still_apply_outside_a_review_scope() -> None:
    sent = redact_for_provider(_section(".env", "TOKEN=abcdefgh"), _HOSTED)

    assert f"TOKEN={MARKER}" in sent


# --- Cross-check: the transport sends the masked text --------------------------


def test_analyze_raw_sends_the_masked_prompt_to_a_hosted_provider() -> None:
    from repolens.llm.transport import analyze_raw

    sent: list[str] = []

    def fake(prompt, model_cfg, *, client=None, on_delta=None):
        sent.append(prompt)
        return "{}"

    with (
        redaction_scope([_AWS]),
        patch("repolens.llm.transport._analyze_openai_compatible", side_effect=fake),
    ):
        analyze_raw(f"key={_AWS}", _HOSTED)

    assert sent == [f"key={MARKER}"]


def test_analyze_raw_sends_the_original_prompt_to_local_ollama() -> None:
    from repolens.llm.transport import analyze_raw

    sent: list[str] = []

    def fake(prompt, model_cfg, *, client=None, on_delta=None):
        sent.append(prompt)
        return "{}"

    cfg = ModelConfig(provider="ollama", model="qwen", lock=False)
    with (
        redaction_scope([_AWS]),
        patch("repolens.llm.transport._analyze_openai_compatible", side_effect=fake),
    ):
        analyze_raw(f"key={_AWS}", cfg)

    assert sent == [f"key={_AWS}"]


# --- Performance --------------------------------------------------------------


def test_masking_a_large_pack_stays_fast() -> None:
    secrets = {f"secret-value-{index:04d}-xyz" for index in range(200)}
    body = "\n".join(
        f"line {index} uses secret-value-{index % 200:04d}-xyz" for index in range(40_000)
    )
    prompt = _section("big.py", body)

    started = time.perf_counter()
    text, count = redact_text(prompt, secrets)
    elapsed = time.perf_counter() - started

    assert count == 40_000
    assert "secret-value-" not in text
    assert elapsed < 2.0
