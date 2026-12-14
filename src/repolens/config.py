"""Configuration loading (flags > env > project.toml > user.toml)."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from repolens.providers import ALLOWED_KEY_ENVS, ProviderName, default_key_env_for

AdaptiveMode = Literal["auto", "full", "changed"]

# Project .repolens.toml must not silently redirect network / credential selection.
PROJECT_MODEL_DENY = frozenset({"base_url", "api_key_env", "provider"})


class ModelConfig(BaseModel):
    provider: ProviderName | None = None
    model: str | None = None
    api_key_env: str | None = None
    base_url: str | None = None
    # Time to wait for the first token (seconds). None → provider default.
    timeout_seconds: float | None = None
    # After the first token, abort only when the stream is silent this long.
    silence_timeout_seconds: float = 300.0
    # Serialize local one-model servers. Cloud providers ignore this.
    lock: bool = True
    # Set by the CLI. None means "use lock and the host check". Not a toml knob.
    lock_cli: bool | None = None
    # Automatic fallback (Cloud LLM -> Ollama -> SAST scanners & heuristics)
    fallback: bool = True
    # Unset: no ceiling. Checked once after Fast Brain, before the model call.
    memory_ceiling_mb: int | None = Field(default=None, ge=1)
    # When true and the process is over the ceiling, stop with exit 2.
    # A pass that already started is not killed.
    memory_abort: bool = False


class GeneralConfig(BaseModel):
    default_mode: str = "review"
    report_dir: str = "reports"
    # LLM / deep sample inventory (Slow Brain). Fast Brain uses [fast_brain].max_files.
    max_files: int = 200


class NearClonesConfig(BaseModel):
    """Fast Brain near-clone detection (line/hash windows, dual caps)."""

    enabled: bool = True
    window_lines: int = 12
    stride: int = 6
    min_occurrences: int = 2
    max_clusters: int = 50
    max_findings: int = 10
    medium_at_occurrences: int = 4
    header_comment_lines: int = 15
    exclude_globs: list[str] = Field(default_factory=list)


class FastBrainConfig(BaseModel):
    """Phase 6.11 Lane 1: whole-tree deterministic heuristics (not the LLM pack)."""

    # 0 = no cap beyond ignores / per-file size.
    max_files: int = 10_000
    parallel_workers: int = 0
    # When True, heuristic hits at severity_floor can wake --ci LLM triage.
    triage_include_heuristics: bool = True
    near_clones: NearClonesConfig = Field(default_factory=NearClonesConfig)


class TrivyScannerConfig(BaseModel):
    """Registry env forwarding and optional ``trivy image`` refs."""

    pass_registry_env: bool = True
    images: list[str] = Field(default_factory=list)


class ScannersConfig(BaseModel):
    enabled: list[str] = Field(default_factory=lambda: ["gitleaks", "semgrep", "osv"])
    require: bool = False
    # Phase 6.2: emit CycloneDX + license notes when Trivy is available
    sbom: bool = True
    licenses: bool = True
    trivy: TrivyScannerConfig = Field(default_factory=TrivyScannerConfig)


class LocalLearningConfig(BaseModel):
    enabled: bool = False
    cache_dir: str = ".repolens"


class AdaptiveConfig(BaseModel):
    """Phase 5 fingerprint cache + timeout recommendations."""

    enabled: bool = True
    mode: AdaptiveMode = "auto"
    timeout_margin: float = 1.3
    min_timeout_seconds: float = 120
    max_timeout_seconds: float = 3600


class CoverageConfig(BaseModel):
    """Project-declared checklist accounting (safe; no --trust-project-config)."""

    na: dict[str, str] = Field(default_factory=dict)
    covered: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def flatten_toml_dotted_keys(cls, data: Any) -> Any:
        """Unquoted ``sec.xss_csrf`` keys become nested TOML tables — flatten them."""
        if not isinstance(data, dict):
            return data
        out = dict(data)
        for field in ("na", "covered"):
            if field in out:
                out[field] = _flatten_dotted_map(out[field])
        return out


def _flatten_dotted_map(raw: Any, *, prefix: str = "") -> dict[str, str]:
    """Merge nested TOML tables into dotted coverage id keys."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in raw.items():
        full = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            out.update(_flatten_dotted_map(value, prefix=full))
        elif isinstance(value, str):
            out[full] = value
        else:
            raise ValueError(
                f"Coverage seed {full!r} must be a string, got {type(value).__name__}"
            )
    return out


class DeepConfig(BaseModel):
    """Multi-pass deep coverage review (heuristics + chunked P1→P3)."""

    enabled: bool = True
    chars_per_pass: int = 100_000
    # Cap deep band passes (1 = P1-only iteration). None / 0 = all bands for mode.
    max_passes: int | None = None
    mega_file_lines: int = 500
    # Empty list falls back to package defaults in mega_files / runner.
    mega_file_exclude_globs: list[str] = Field(default_factory=list)
    # Extra generated trees to leave out of the review. Package defaults
    # (bin/, gen/, test_output/, out/, *.mcgen) always apply.
    skip_paths: list[str] = Field(default_factory=list)
    # Empty map → packaged FP-calibration defaults (see repolens.fp_calibrations).
    # Set an id to false to disable; unknown ids are ignored.
    fp_calibrations: dict[str, bool] = Field(default_factory=dict)
    # Phase 6.7: Critical(/High) self-consistency — off | heuristic | llm
    critical_consistency: str = "off"
    critical_consistency_include_high: bool = False
    # Soft-demote LLM/heuristic issues from local feedback.jsonl false_positives
    feedback_calibrations: bool = True
    # Phase 6.9: best-effort SCA usage hints + clustering + opt-in location verify
    usage_hints: bool = True
    cluster_duplicates: bool = True
    verify_findings: bool = False
    # None → auto 75/55; 0 → off; 1..100 → pin
    vacuous_pass_confidence_floor: int | None = None
    # Role-aware packs (P1/P2/P3 distinct budgets; P3 outlines; rolling summaries).
    # Default off until dogfood; enable with [deep] role_packs = true.
    role_packs: bool = False
    # Expand --git-diff pack with direct import neighbours (grimp).
    blast_radius: bool = True
    # Apply skip globs from ``repolens learn adapt`` only when that file exists.
    learned_prefs: bool = False
    # One instruction JSON file, or a directory of p1.json / p2.json / p3.json / coverage.json.
    dspy_program: str = ""

    def extra_skip_globs(self) -> list[str]:
        """Project globs added on top of the package skip defaults."""
        return [*self.mega_file_exclude_globs, *self.skip_paths]


class ExplainConfig(BaseModel):
    """Phase 6 per-issue deep-dive explain + diagrams."""

    enabled: bool = True
    diagram: str = "mermaid"  # mermaid | off
    render_image: str = "auto"  # auto | always | never


class CiConfig(BaseModel):
    """Phase 6.3 CI / PR triage routing (also enabled by ``--ci``)."""

    triage_routing: bool = False
    # When True, LLM may still run even if scanners are clean (non-CI / audit).
    llm_on_clean_diff: bool = False
    max_triage_files: int = 8
    max_snippet_chars: int = 8_000
    max_llm_passes_in_ci: int = 1
    # Minimum scanner severity that counts as a triage hit.
    severity_floor: str = "HIGH"
    # ``--fail-on`` considers scanner-sourced findings only when triage/CI is on.
    fail_on_scanner_only: bool = True


class PacksConfig(BaseModel):
    """Phase 6.10 optional domain packs / compliance overlays (off by default)."""

    enabled: list[str] = Field(default_factory=list)
    # Alias accepted in .repolens.toml — merged into ``enabled`` at resolve time.
    overlays: list[str] = Field(default_factory=list)

    def resolved(self) -> list[str]:
        """Deduped pack ids from ``enabled`` + ``overlays`` (stable order)."""
        out: list[str] = []
        seen: set[str] = set()
        for raw in [*self.enabled, *self.overlays]:
            pid = (raw or "").strip().lower()
            if not pid or pid in seen:
                continue
            seen.add(pid)
            out.append(pid)
        return out


class GraphConfig(BaseModel):
    """G1: Python import graph (grimp) knobs."""

    enabled: bool = True
    type_only: Literal["ignore", "warn"] = "ignore"
    local_imports: Literal["exclude", "include"] = "exclude"
    critical_scc_size: int = 8
    packages: list[str] = Field(default_factory=list)
    ratchet: bool = False
    baseline_path: str = ".repolens/baseline.json"
    require_baseline: bool = False
    extra_edges: str = ""
    scip: str = ""
    tree_sitter: bool = True


class ComplexityConfig(BaseModel):
    """Fast Brain cyclomatic + cognitive (Python stdlib ast at MVP)."""

    enabled: bool = True
    hotspot_limit: int = Field(default=10, ge=0, le=50)
    top_n_ai_explanations: int = Field(default=5, ge=0, le=10)
    cyclomatic_high: int = Field(default=20, ge=11, le=50)
    cognitive_high: int = Field(default=25, ge=16, le=100)


class TestingConfig(BaseModel):
    """Fast Brain test inventory (Python ast case counts)."""

    inventory: bool = True


class RepoLensConfig(BaseModel):
    general: GeneralConfig = Field(default_factory=GeneralConfig)
    model: ModelConfig = Field(default_factory=ModelConfig)
    scanners: ScannersConfig = Field(default_factory=ScannersConfig)
    local_learning: LocalLearningConfig = Field(default_factory=LocalLearningConfig)
    adaptive: AdaptiveConfig = Field(default_factory=AdaptiveConfig)
    coverage: CoverageConfig = Field(default_factory=CoverageConfig)
    deep: DeepConfig = Field(default_factory=DeepConfig)
    explain: ExplainConfig = Field(default_factory=ExplainConfig)
    ci: CiConfig = Field(default_factory=CiConfig)
    packs: PacksConfig = Field(default_factory=PacksConfig)
    fast_brain: FastBrainConfig = Field(default_factory=FastBrainConfig)
    graph: GraphConfig = Field(default_factory=GraphConfig)
    complexity: ComplexityConfig = Field(default_factory=ComplexityConfig)
    testing: TestingConfig = Field(default_factory=TestingConfig)


def user_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "repolens" / "config.toml"
    return Path.home() / ".config" / "repolens" / "config.toml"


def load_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as fh:
        return tomllib.load(fh)


def merge_dicts(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge_dicts(out[key], value)  # type: ignore[arg-type]
        else:
            out[key] = value
    return out


def sanitize_project_config(project: dict[str, Any], *, trust_project: bool) -> dict[str, Any]:
    """Strip credential/network model fields from untrusted project config."""
    return project if trust_project else _sanitize_untrusted(project)


def _sanitize_untrusted(project: dict[str, Any]) -> dict[str, Any]:
    cleaned = _drop_untrusted_dspy_program(project)
    if "model" not in cleaned:
        return cleaned
    model = cleaned.get("model")
    if not isinstance(model, dict):
        return cleaned
    model_clean = {k: v for k, v in model.items() if k not in PROJECT_MODEL_DENY}
    return {**cleaned, "model": model_clean}


def _drop_untrusted_dspy_program(project: dict[str, Any]) -> dict[str, Any]:
    """A reviewed tree must not choose the instruction file sent to the model."""
    deep = project.get("deep")
    if not isinstance(deep, dict) or "dspy_program" not in deep:
        return project
    kept = {key: value for key, value in deep.items() if key != "dspy_program"}
    return {**project, "deep": kept}


def env_overrides() -> dict[str, Any]:
    """Overlay from REPOLENS_* environment variables."""
    model: dict[str, Any] = {}
    if provider := os.environ.get("REPOLENS_PROVIDER"):
        model["provider"] = provider
    if name := os.environ.get("REPOLENS_MODEL"):
        model["model"] = name
    if base := os.environ.get("REPOLENS_BASE_URL"):
        model["base_url"] = base
    if key_env := os.environ.get("REPOLENS_API_KEY_ENV"):
        model["api_key_env"] = key_env
    if timeout := os.environ.get("REPOLENS_TIMEOUT"):
        try:
            model["timeout_seconds"] = float(timeout)
        except ValueError as exc:
            raise ValueError(
                f"REPOLENS_TIMEOUT must be a number of seconds, got {timeout!r}"
            ) from exc

    general: dict[str, Any] = {}
    if report_dir := os.environ.get("REPOLENS_REPORT_DIR"):
        general["report_dir"] = report_dir

    data: dict[str, Any] = {}
    if model:
        data["model"] = model
    if general:
        data["general"] = general
    return data


def _validate_api_key_env(cfg: RepoLensConfig) -> None:
    env_name = cfg.model.api_key_env
    if env_name and env_name not in ALLOWED_KEY_ENVS:
        raise ValueError(
            f"Unsupported api_key_env {env_name!r}. "
            f"Allowed: {', '.join(sorted(ALLOWED_KEY_ENVS))}"
        )


def load_config(
    project_root: Path | None = None,
    *,
    trust_project: bool = False,
) -> RepoLensConfig:
    data: dict[str, Any] = {}
    data = merge_dicts(data, load_toml(user_config_path()))
    if project_root is not None:
        project = load_toml(project_root / ".repolens.toml")
        project = sanitize_project_config(project, trust_project=trust_project)
        data = merge_dicts(data, project)
    data = merge_dicts(data, env_overrides())
    cfg = RepoLensConfig.model_validate(data)
    _validate_api_key_env(cfg)
    return cfg


def resolve_api_key(model: ModelConfig) -> str | None:
    env_name = model.api_key_env or default_key_env_for(model.provider)
    if not env_name:
        return None
    if env_name not in ALLOWED_KEY_ENVS:
        raise ValueError(
            f"Unsupported api_key_env {env_name!r}. "
            f"Allowed: {', '.join(sorted(ALLOWED_KEY_ENVS))}"
        )
    value = os.environ.get(env_name)
    return value if value else None


def write_user_config(
    *,
    provider: str | None,
    model: str | None = None,
    api_key_env: str | None = None,
    base_url: str | None = None,
    timeout_seconds: float | None = None,
    path: Path | None = None,
) -> Path:
    """Write a minimal user config (used by `repolens init`)."""
    target = path or user_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Generated by `repolens init`. Do not commit API keys.",
        "",
        "[general]",
        'report_dir = "reports"',
        "",
        "[model]",
    ]
    if provider:
        lines.append(f'provider = "{provider}"')
    else:
        lines.append(
            '# provider = "openai"  # openai | anthropic | deepseek | openai_compatible | ollama'
        )
    if model:
        lines.append(f'model = "{model}"')
    if api_key_env:
        lines.append(f'api_key_env = "{api_key_env}"')
    if base_url:
        lines.append(f'base_url = "{base_url}"')
    if timeout_seconds is not None:
        lines.append(f"timeout_seconds = {timeout_seconds:g}")
    elif provider == "ollama":
        # Local models often need longer than cloud APIs for large prompts.
        lines.append("timeout_seconds = 900")
    lines.append("")
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def resolve_report_dir(root: Path, report_dir: str) -> Path:
    """Resolve report directory under project root (reject escapes)."""
    candidate = Path(report_dir)
    if candidate.is_absolute():
        raise ValueError(
            f"report_dir must be relative to the project root, got absolute path: {report_dir}"
        )
    resolved = (root / candidate).resolve()
    root_resolved = root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(
            f"report_dir escapes project root: {report_dir}"
        ) from exc
    return resolved
