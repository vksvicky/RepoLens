"""RepoLens CLI app shell, init, and shared helpers."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from repolens import __version__
from repolens.cli.exit_codes import EXIT_BAD_INPUT
from repolens.cli.review_options import (
    option_init_base_url,
    option_init_force,
    option_init_model,
    option_init_provider,
)
from repolens.config import write_user_config
from repolens.sources import SourceError

app = typer.Typer(
    name="repolens",
    help="Structured security and architecture reviews for any repository.",
    no_args_is_help=True,
)
plugins_app = typer.Typer(
    name="plugins",
    help="Manage optional scanner plugins (gitleaks, Semgrep, OSV-Scanner).",
    no_args_is_help=True,
)
learn_app = typer.Typer(
    name="learn",
    help="Opt-in local learning (on-disk index + memory).",
    no_args_is_help=True,
)
adaptive_app = typer.Typer(
    name="adaptive",
    help="Per-project fingerprint cache and timeout recommendations.",
    no_args_is_help=True,
)
packs_app = typer.Typer(
    name="packs",
    help="Optional domain packs (Azure Sentinel / SOAR, …).",
    no_args_is_help=True,
)
baseline_app = typer.Typer(
    name="baseline",
    help="Cyclicity baseline (set / show) for the import-graph ratchet.",
    no_args_is_help=True,
)
check_app = typer.Typer(
    name="check",
    help="Graph-only cyclicity ratchet check (CI / pre-commit gate).",
    invoke_without_command=True,
)
app.add_typer(plugins_app, name="plugins")
app.add_typer(learn_app, name="learn")
app.add_typer(adaptive_app, name="adaptive")
app.add_typer(packs_app, name="packs")
app.add_typer(baseline_app, name="baseline")
app.add_typer(check_app, name="check")
console = Console(stderr=True)

_EMPTY_PATH_HELP = (
    "--path is empty. In bash/zsh assign without `set` or spaces around `=`: "
    "TARGET=/Users/[username]/Development/[your-project]  "
    "(not: set TARGET = …). Example: --path /Users/jackfrost/Development/acme-api"
)


def _coerce_local_path(path: str | Path | None) -> Path | None:
    """Convert CLI --path; reject empty strings (Path('') would silently become '.')."""
    if path is None:
        return None
    if isinstance(path, str) and not path.strip():
        raise SourceError(_EMPTY_PATH_HELP)
    return Path(path)


@app.callback()
def main() -> None:
    """RepoLens CLI."""


@app.command()
def version() -> None:
    """Print RepoLens version."""
    typer.echo(__version__)


@app.command("init")
def init_cmd(
    provider: str | None = option_init_provider(),
    model: str | None = option_init_model(),
    base_url: str | None = option_init_base_url(),
    force: bool = option_init_force(),
) -> None:
    """First-run setup: write ~/.config/repolens/config.toml (BYOK, Ollama, or scanners-only)."""
    _body_init(provider, model, base_url, force)


def _init_provider_defaults() -> dict[str, tuple[str | None, str | None, str | None]]:
    from repolens.providers import PROVIDER_ALIASES

    defaults: dict[str, tuple[str | None, str | None, str | None]] = {
        "openai": ("gpt-4.1-mini", "OPENAI_API_KEY", None),
        "anthropic": ("claude-sonnet-4-20250514", "ANTHROPIC_API_KEY", None),
        "deepseek": ("deepseek-chat", "DEEPSEEK_API_KEY", "https://api.deepseek.com/v1"),
        "openai_compatible": (
            "gpt-4.1-mini",
            "REPOLENS_API_KEY",
            "https://api.openai.com/v1",
        ),
        "ollama": (None, None, "http://127.0.0.1:11434/v1"),
        "gemini": (
            "gemini-2.0-flash",
            "GEMINI_API_KEY",
            "https://generativelanguage.googleapis.com/v1beta",
        ),
        "vertex": ("gemini-2.0-flash", "VERTEX_ACCESS_TOKEN", None),
        "bedrock": ("amazon.nova-lite-v1:0", "AWS_ACCESS_KEY_ID", None),
    }
    for alias_name, alias in PROVIDER_ALIASES.items():
        defaults[alias_name] = (alias.default_model, alias.api_key_env, alias.base_url)
    return defaults


def _write_none_provider() -> None:
    written = write_user_config(provider=None)
    console.print(f"[green]Wrote[/green] {written}")
    console.print(
        "No AI provider configured. Use [cyan]--dry-run[/cyan], "
        "[cyan]--scanners-only[/cyan] after [cyan]repolens plugins install[/cyan], "
        "or re-run [cyan]repolens init --provider ollama|openai[/cyan]. "
        "See docs/setup-ai-and-scanners.md and docs/scanners.md"
    )


_MODEL_NAME_PREVIEW = 5


def _resolve_ollama_init_model(model: str | None) -> str | None:
    from repolens.llm import resolve_ollama_model

    chosen_model, installed = resolve_ollama_model(model)
    if installed and (model is None or not model.strip()):
        console.print(
            f"[dim]Using installed Ollama model:[/dim] {chosen_model} "
            f"(from {', '.join(installed[:_MODEL_NAME_PREVIEW])}"
            f"{'…' if len(installed) > _MODEL_NAME_PREVIEW else ''})"
        )
    elif not installed:
        console.print(
            "[yellow]No Ollama models found.[/yellow] "
            f"Pull one first, e.g. [cyan]ollama pull {chosen_model}[/cyan], "
            "or pass [cyan]--model[/cyan] after pulling."
        )
    return chosen_model


def _print_init_success_hints(
    *,
    provider: str,
    chosen_model: str | None,
    key_env: str | None,
    alias: object | None,
) -> None:
    if key_env:
        console.print(f"Export your key: [cyan]export {key_env}=...[/cyan]")
    if provider == "vertex":
        console.print(
            "[dim]Also set VERTEX_PROJECT (or GOOGLE_CLOUD_PROJECT) and optional "
            "VERTEX_LOCATION. Token: VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token) "
            "or pip install 'repolens-audit[vertex]' for ADC.[/dim]"
        )
    if provider == "bedrock":
        console.print(
            "[dim]Also set AWS_SECRET_ACCESS_KEY, AWS_REGION "
            "(and AWS_SESSION_TOKEN if using temporary creds).[/dim]"
        )
    if alias is not None and getattr(alias, "notes", None):
        console.print(f"[dim]{alias.notes}[/dim]")
    if provider == "ollama":
        console.print(
            f"Config model is [cyan]{chosen_model}[/cyan]. "
            "Change anytime with [cyan]repolens init[/cyan] "
            "or edit the file."
        )
    console.print("Try: [cyan]repolens review --path . --dry-run[/cyan]")
    console.print("Optional scanners: [cyan]repolens plugins status[/cyan]")


def _require_init_provider(provider: str | None) -> str:
    from repolens.cli.init_flow import prompt_first_run_provider, stdin_is_interactive
    from repolens.providers import INIT_PROVIDERS

    if provider is None or not provider.strip():
        if stdin_is_interactive():
            provider = prompt_first_run_provider()
        else:
            console.print("[red]Pass --provider[/red] (or re-run interactively).")
            raise typer.Exit(code=EXIT_BAD_INPUT)
    chosen = provider.strip().lower()
    if chosen not in INIT_PROVIDERS:
        console.print(
            f"[red]Unknown provider:[/red] {chosen}. Choose from {sorted(INIT_PROVIDERS)}"
        )
        raise typer.Exit(code=EXIT_BAD_INPUT)
    return chosen


def _resolve_existing_init(
    provider: str | None,
    model: str | None,
    base_url: str | None,
    force: bool,
) -> tuple[str | None, str | None, str | None, bool]:
    from repolens.cli.init_flow import (
        confirm_overwrite,
        load_existing_init_answers,
        prompt_override_answers,
        stdin_is_interactive,
    )
    from repolens.config import user_config_path

    path = user_config_path()
    if not path.exists() or force:
        return provider, model, base_url, False
    existing = load_existing_init_answers(path)
    if not stdin_is_interactive():
        console.print(f"[yellow]Config already exists:[/yellow] {path}")
        console.print(
            "Re-run interactively to override, or pass [cyan]--force[/cyan] "
            "to overwrite without asking."
        )
        raise typer.Exit(code=EXIT_BAD_INPUT)
    if not confirm_overwrite(path):
        console.print(f"Kept existing config: {path}")
        return provider, model, base_url, True
    answers = prompt_override_answers(
        existing,
        _init_provider_defaults(),
        provider_flag=provider,
        model_flag=model,
        base_url_flag=base_url,
    )
    return answers.provider, answers.model, answers.base_url, False


def _body_init(
    provider: str | None,
    model: str | None,
    base_url: str | None,
    force: bool,
) -> None:
    from repolens.providers import PROVIDER_ALIASES

    provider, model, base_url, kept = _resolve_existing_init(
        provider, model, base_url, force
    )
    if kept:
        return

    provider = _require_init_provider(provider)
    if provider == "none":
        _write_none_provider()
        return

    defaults = _init_provider_defaults()
    default_model, key_env, base = defaults[provider]
    chosen_model = model or default_model
    chosen_base = base_url or base
    alias = PROVIDER_ALIASES.get(provider)
    if alias and alias.requires_base_url and not base_url:
        console.print(
            f"[red]{provider}[/red] requires [cyan]--base-url[/cyan] "
            "(Azure resource endpoint). " + (alias.notes or "")
        )
        raise typer.Exit(code=EXIT_BAD_INPUT)
    if provider == "openai_compatible" and not base_url:
        console.print(
            "[yellow]openai_compatible[/yellow] usually needs "
            "[cyan]--base-url[/cyan] (e.g. Azure / Groq / OpenRouter / LM Studio). "
            f"Writing placeholder [dim]{chosen_base}[/dim] — edit config if wrong."
        )
    if provider == "ollama" and not model:
        chosen_model = _resolve_ollama_init_model(model)
    written = write_user_config(
        provider=provider,
        model=chosen_model,
        api_key_env=key_env,
        base_url=chosen_base,
    )
    console.print(f"[green]Wrote[/green] {written}")
    _print_init_success_hints(
        provider=provider,
        chosen_model=chosen_model,
        key_env=key_env,
        alias=alias,
    )


def run() -> None:
    app()


if __name__ == "__main__":
    app()
