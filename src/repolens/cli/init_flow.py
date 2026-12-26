"""Interactive prompts for `repolens init` when a user config already exists."""

from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import typer
from rich.console import Console

from repolens.cli.exit_codes import EXIT_BAD_INPUT
from repolens.config import load_toml

console = Console()

PROVIDER_PROMPT = (
    "Provider (openai / anthropic / deepseek / openai_compatible / ollama / "
    "gemini / vertex / bedrock / azure / mistral / groq / openrouter / none)"
)


@dataclass(frozen=True)
class InitAnswers:
    provider: str | None = None
    model: str | None = None
    base_url: str | None = None


def stdin_is_interactive() -> bool:
    return sys.stdin.isatty()


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def load_existing_init_answers(path: Path) -> InitAnswers:
    try:
        data = load_toml(path)
    except tomllib.TOMLDecodeError as exc:
        console.print(f"[red]Existing config is not valid TOML:[/red] {path}")
        console.print(str(exc))
        raise typer.Exit(code=EXIT_BAD_INPUT) from exc
    model = data.get("model")
    block = model if isinstance(model, dict) else {}
    return InitAnswers(
        provider=_text(block.get("provider")),
        model=_text(block.get("model")),
        base_url=_text(block.get("base_url")),
    )


def confirm_overwrite(path: Path) -> bool:
    console.print(f"[yellow]Config already exists:[/yellow] {path}")
    return bool(typer.confirm("Override existing config?", default=False))


def prompt_with_default(label: str, default: str | None) -> str:
    if default:
        return str(typer.prompt(label, default=default)).strip()
    return str(typer.prompt(label)).strip()


def _shown_default(
    flag: str | None,
    existing: str | None,
    fallback: str | None,
) -> str | None:
    if flag and flag.strip():
        return flag.strip()
    if existing:
        return existing
    return fallback


def prompt_override_answers(
    existing: InitAnswers,
    defaults: dict[str, tuple[str | None, str | None, str | None]],
    *,
    provider_flag: str | None,
    model_flag: str | None,
    base_url_flag: str | None,
) -> InitAnswers:
    from repolens.providers import INIT_PROVIDERS

    provider_default = _shown_default(provider_flag, existing.provider, None)
    provider = prompt_with_default(PROVIDER_PROMPT, provider_default).lower()
    if provider not in INIT_PROVIDERS:
        console.print(
            f"[red]Unknown provider:[/red] {provider}. Choose from {sorted(INIT_PROVIDERS)}"
        )
        raise typer.Exit(code=EXIT_BAD_INPUT)
    if provider == "none":
        return InitAnswers(provider="none")
    default_model, _key_env, default_base = defaults.get(provider, (None, None, None))
    same_provider = existing.provider == provider
    model_default = _shown_default(
        model_flag,
        existing.model if same_provider else None,
        default_model,
    )
    if provider == "ollama" and not model_default:
        from repolens.llm import resolve_ollama_model

        model_default, _installed = resolve_ollama_model(None)
    model = prompt_with_default("Model", model_default)
    base_default = _shown_default(
        base_url_flag,
        existing.base_url if same_provider else None,
        default_base,
    )
    base_url = base_url_flag
    if _needs_base_url_prompt(provider, base_default, default_base, existing, same_provider):
        prompted = prompt_with_default("Base URL", base_default)
        base_url = prompted or None
    return InitAnswers(provider=provider, model=model or None, base_url=base_url)


def _needs_base_url_prompt(
    provider: str,
    base_default: str | None,
    default_base: str | None,
    existing: InitAnswers,
    same_provider: bool,
) -> bool:
    from repolens.providers import PROVIDER_ALIASES

    alias = PROVIDER_ALIASES.get(provider)
    if alias is not None and alias.requires_base_url:
        return True
    if provider == "openai_compatible":
        return True
    return bool(base_default or default_base or (existing.base_url and same_provider))


def prompt_first_run_provider() -> str:
    return prompt_with_default(PROVIDER_PROMPT, None).lower()
