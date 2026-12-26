"""One deep-pass LLM call and the checklist closure follow-up."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from repolens.config import RepoLensConfig
from repolens.deep import (
    build_deep_prompt,
    coverage_checklist_tail,
    coverage_closure_prompt,
)
from repolens.llm import default_model
from repolens.pipeline.deep_job import DeepJob
from repolens.pipeline.prompt import _append_source_files
from repolens.progress import LlmGenerateProgress, ReviewProgress
from repolens.project_setup import context_hash, context_prompt
from repolens.schema import FindingReport, PassTiming, Summary


def _ollama_wait_bits(progress: LlmGenerateProgress, base: str | None) -> list[str]:
    """Heartbeat text for one pass. The host line is not repeated here."""
    del base
    return [progress.summary()]


def _pass_report(result, pass_name: str, prog: ReviewProgress) -> FindingReport:
    if result.layer == "degraded":
        prog.phase(f"LLM: pass {pass_name} degraded — merging partial/empty result")
    if result.report is not None:
        return result.report
    return FindingReport(
        confidence=0,
        summary=Summary(),
        issues=[],
        durabilityGaps=[f"llm.schema_invalid:{pass_name}"],
    )


def _run_deep_pass(job: DeepJob):
    idx = job.idx
    n = job.n
    deep_pass = job.deep_pass
    prompt_prefix = job.prompt_prefix
    cfg = job.cfg
    prog = job.prog
    raw_dir = job.raw_dir
    model_name = job.model_name
    provider = job.provider
    from repolens.llm_structured import analyze_structured

    prog.phase(f"→ Deep pass {idx}/{n} ({deep_pass.name})…")
    prompt = _prompt_for_pass(job)
    pack_mode = getattr(deep_pass, "pack_mode", "full") or "full"
    prompt = _append_source_files(
        prompt,
        deep_pass.files,
        pack_mode=pack_mode,
        file_pack_modes=getattr(deep_pass, "file_pack_modes", None) or None,
    )
    prompt += coverage_checklist_tail(deep_pass.coverage_ids)
    if prompt_prefix:
        prompt = prompt_prefix + "\n\n" + prompt
    wait_label = f"Deep pass {idx}/{n} ({deep_pass.name}) — {model_name} via {provider}"
    wait_hint = (
        "streaming chat completions; "
        f"prompt ≈ {len(prompt):,} chars; "
        f"{len(deep_pass.files)} file(s); "
        f"mode={pack_mode}; "
        f"{len(deep_pass.coverage_ids)} coverage id(s)"
    )
    gen = LlmGenerateProgress()
    total = job.files_total or len(deep_pass.files)
    gen.file_work = f"{job.files_done} of {total} files"
    if provider == "ollama":
        from repolens.provider_status import ollama_running_summary

        live = ollama_running_summary(cfg.model.base_url)
        if live:
            prog.detail(live)
    from repolens.pipeline.pass_timing import StreamClock

    clock = StreamClock()

    def on_delta(text: str) -> None:
        clock.note_chunk(text)
        gen.note_delta(text)

    def status_fn(progress: LlmGenerateProgress = gen) -> str | None:
        return progress.summary()

    clock.start()
    with prog.waiting(wait_label, hint=wait_hint, status_fn=status_fn):
        result = analyze_structured(
            prompt,
            cfg.model,
            pass_id=deep_pass.name,
            progress=prog,
            raw_dir=raw_dir,
            on_delta=on_delta,
        )
    clock.finish()
    gen.mark_done()
    report = _pass_report(result, deep_pass.name, prog)
    degraded = result.layer == "degraded" or result.report is None
    attempts = int(getattr(result, "repair_attempts", 0) or 0)
    chars_in = len(prompt)
    chars_out = len(result.raw_text or "")
    return report, result.raw_text or "", degraded, attempts, chars_in, chars_out, clock


def _prompt_for_pass(job: DeepJob) -> str:
    """Build the band prompt, substituting a compiled instruction when one loaded."""
    from repolens.dspy_program import program_for_pass

    deep_pass = job.deep_pass
    loaded = program_for_pass(job.cfg.deep.dspy_program, Path(job.root), deep_pass.name)
    return build_deep_prompt(
        deep_pass,
        job.rules,
        deep_pass.coverage_ids,
        pack_ids=job.pack_ids,
        instruction_tail=loaded.tail,
        format_hint=loaded.hint,
    )

def _merge_closure(report: FindingReport, extra: FindingReport) -> FindingReport:
    from repolens.deep import is_unmeasured_model_claim

    added = [
        issue for issue in extra.issues if not is_unmeasured_model_claim(issue)
    ]
    report.issues = list(report.issues) + added
    from repolens.scanners.sca import note_added_raw_findings

    note_added_raw_findings(report, added)
    report.durabilityGaps = list(report.durabilityGaps) + list(extra.durabilityGaps)
    report.summary = report.recount_summary()
    return report


CLOSURE_BATCH_SIZE = 10  # a local model drops the tail of a longer checklist answer


def closure_batches(missed: list[str], size: int = CLOSURE_BATCH_SIZE) -> list[list[str]]:
    """Unanswered ids grouped by band (first-seen order), at most ``size`` per call."""
    groups: dict[str, list[str]] = {}
    for cid in missed:
        group = groups.setdefault(cid.split(".", 1)[0], [])
        if cid not in group:
            group.append(cid)
    return [
        ids[start : start + size]
        for ids in groups.values()
        for start in range(0, len(ids), size)
    ]


def _closure_timing(clock, gen, prompt: str, raw_text: str, wait_before: float) -> PassTiming:
    """Queue wait and generation time for one closure call."""
    from repolens.llm.model_lock import queue_wait_seconds
    from repolens.pipeline.pass_timing import live_pass_timing

    clock.finish()
    gen.mark_done()
    waited = round(max(0.0, queue_wait_seconds() - wait_before), 1)
    return live_pass_timing(
        "coverage",
        queue_wait_seconds=waited,
        prompt_chars=len(prompt),
        raw_text=raw_text,
        clock=clock,
    )


def _saved_closure(project: Path, cache_key: object) -> FindingReport | None:
    """Fresh band answers make a saved closure stale."""
    from repolens.pipeline.pass_cache import load_pass
    from repolens.pipeline.pass_timing import live_band_pass_ran

    if live_band_pass_ran():
        return None
    return load_pass(project, cache_key)


def _apply_coverage_closure(
    report: FindingReport,
    missed: list[str],
    *,
    cfg: RepoLensConfig,
    prog: ReviewProgress,
    raw_dir: Path,
    root: Path | None = None,
) -> FindingReport:
    """Short follow-up calls for checklist ids the band passes left unanswered."""
    if not missed:
        return report
    from repolens.dspy_program import program_for_pass
    from repolens.na_truth import inventory_facts_for_closure
    from repolens.pipeline.pass_timing import combine_pass_timings, record_pass_timing

    project = root or raw_dir.parent
    inventory = []
    if root is not None:
        from repolens.inventory import scan_inventory

        inventory = scan_inventory(
            root,
            max_files=0,
            skip_globs=list(cfg.deep.skip_paths),
        ).files
    call = _ClosureCall(
        cfg=cfg,
        prog=prog,
        raw_dir=raw_dir,
        loaded=program_for_pass(cfg.deep.dspy_program, project, "coverage"),
        facts=inventory_facts_for_closure(inventory),
        context=context_prompt(project),
        context_digest=context_hash(project),
    )
    batches = closure_batches(missed)
    prog.phase(
        f"→ Coverage closure: {len(missed)} unanswered checklist id(s) "
        f"in {len(batches)} call(s)…"
    )
    timings: list[PassTiming] = []
    try:
        for index, ids in enumerate(batches, start=1):
            extra, timing = call.ask(ids, label=f"{index}/{len(batches)}")
            timings.append(timing)
            if extra is not None:
                report = _merge_closure(report, extra)
    finally:
        if timings:
            record_pass_timing(combine_pass_timings("coverage", timings))
    return report


@dataclass
class _ClosureCall:
    cfg: RepoLensConfig
    prog: ReviewProgress
    raw_dir: Path
    loaded: Any
    facts: list[str]
    context: str = ""
    context_digest: str | None = None

    def ask(self, ids: list[str], *, label: str) -> tuple[FindingReport | None, PassTiming]:
        """One closure call, or its saved answer. No report means the ids stay missed."""
        from repolens.llm.model_lock import queue_wait_seconds
        from repolens.llm_structured import analyze_structured
        from repolens.pipeline.pass_cache import closure_key, save_pass
        from repolens.pipeline.pass_timing import StreamClock, resumed_pass_timing

        cfg = self.cfg
        model_name = cfg.model.model or default_model(cfg.model.provider)
        cache_key = closure_key(
            ids,
            model_name,
            instruction_hash=self.loaded.cache_hash,
            context_hash=self.context_digest,
        )
        cached = _saved_closure(self.raw_dir.parent, cache_key)
        if cached is not None:
            self.prog.phase(
                f"[Slow Brain] Resumed Coverage closure {label} from cache "
                f"({len(cached.issues)} findings)"
            )
            return cached, resumed_pass_timing("coverage")
        provider = cfg.model.provider or "unknown"
        gen = LlmGenerateProgress()
        clock = StreamClock()
        prompt = coverage_closure_prompt(
            ids,
            instruction_tail=self.loaded.tail,
            format_hint=self.loaded.hint,
            inventory_facts=self.facts,
        )
        if self.context:
            prompt = self.context + "\n\n" + prompt
        wait_before = queue_wait_seconds()

        def on_delta(text: str) -> None:
            clock.note_chunk(text)
            gen.note_delta(text)

        clock.start()
        with self.prog.waiting(
            f"Coverage closure {label} — {model_name} via {provider}",
            hint=f"{len(ids)} checklist id(s); no source re-pack",
            status_fn=lambda progress=gen: progress.summary(),
        ):
            result = analyze_structured(
                prompt,
                cfg.model,
                pass_id="coverage",
                progress=self.prog,
                raw_dir=self.raw_dir,
                on_delta=on_delta,
            )
        timing = _closure_timing(clock, gen, prompt, result.raw_text or "", wait_before)
        if result.report is None:
            self.prog.phase(f"Coverage closure {label} returned no report; its ids stay missed")
            return None, timing
        if result.layer != "degraded":
            save_pass(self.raw_dir.parent, cache_key, result.report)
        return result.report, timing
