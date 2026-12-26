"""Merge the model report and write the finished gate files."""

from __future__ import annotations

import logging
import time

from repolens.architecture.fas import review_cycle_cut
from repolens.last_llm import (
    save_last_llm_report,
)
from repolens.pipeline.review_state import ReviewRun
from repolens.pipeline.run_record import _persist_finished_artifacts
from repolens.pipeline.run_support import (
    _apply_verify_and_consistency,
    _attach_complexity,
    _attach_quality,
    _attach_testing,
    _build_finished_provenance,
    stamp_hotspot_importers,
)
from repolens.pipeline.types import ReviewResult
from repolens.triage import (
    stamp_issue_sources,
)


def _merge_llm_report(state: ReviewRun) -> None:
    extra_issues: list = []
    if state.use_deep:
        # Scanners already merged + cross-source deduped in deep_exec.
        if state.graph_issues:
            state.report.issues = list(state.report.issues) + state.graph_issues
            from repolens.scanners.sca import note_added_raw_findings

            note_added_raw_findings(state.report, list(state.graph_issues))
            state.report.summary = state.report.recount_summary()
        if state.scanner_runs or state.scanner_gaps:
            state.report.scannerRuns = list(state.scanner_runs)
            state.report.durabilityGaps = list(state.report.durabilityGaps) + list(
                state.scanner_gaps
            )
    else:
        from repolens.deep import is_unmeasured_model_claim

        state.report.issues = [
            issue
            for issue in state.report.issues
            if not is_unmeasured_model_claim(issue)
        ]
        extra_issues = list(state.non_llm_issues)
        if extra_issues or state.scanner_runs or state.scanner_gaps:
            state.report.issues = list(state.report.issues) + extra_issues
            state.report.scannerRuns = list(state.scanner_runs)
            state.report.durabilityGaps = list(state.report.durabilityGaps) + list(
                state.scanner_gaps
            )
            from repolens.scanners.sca import apply_cross_source_sca_dedupe

            state.report = apply_cross_source_sca_dedupe(state.report)
        else:
            state.report.summary = state.report.recount_summary()

    state.report.issues = stamp_issue_sources(state.report.issues, default_llm=True)
    state.report.llmCompleted = True
    state.report.llmSkipped = False
    state.report.llmReusedFrom = None
    if state.triage_plan is not None:
        state.report.triageHits = state.triage_plan.triage_hits
        state.report.llmBypassed = False
    if state.store is not None:
        save_last_llm_report(
            state.store,
            state.report,
            model=state.model_name,
            mode=state.mode,
        )


def _stamp_finished_report(state: ReviewRun) -> None:
    state.report.durationSeconds = round(time.time() - state.run_started, 1)
    if state.graph_block is not None:
        state.report.graph = state.graph_block
    state.report.cycleCut = review_cycle_cut(state.graph_result, state.expanded_argv)
    if state.change_set_block is not None:
        state.report.changeSet = state.change_set_block
    if state.what_breaks is not None:
        state.report.whatBreaks = state.what_breaks
    if state.graph_gaps:
        state.report.durabilityGaps = list(state.report.durabilityGaps) + [
            g for g in state.graph_gaps if g not in state.report.durabilityGaps
        ]
    if state.supply_chain is not None:
        state.report.supplyChain = state.supply_chain
    if state.inventory_notes:
        state.report.durabilityGaps = list(state.report.durabilityGaps) + [
            n for n in state.inventory_notes if n not in state.report.durabilityGaps
        ]
    from repolens.issue_ids import stamp_issue_ids

    state.report.issues = stamp_issue_ids(stamp_issue_sources(state.report.issues))
    from repolens.cluster import cluster_near_duplicates
    from repolens.feedback_store import apply_feedback_calibrations
    from repolens.suppressions import apply_suppressions

    state.report.issues = apply_feedback_calibrations(
        state.report.issues, state.root, state.cfg.deep
    )
    if state.cfg.deep.cluster_duplicates:
        before_cluster = len(state.report.issues)
        state.report.issues = cluster_near_duplicates(state.report.issues)
        if len(state.report.issues) < before_cluster:
            state.prog.detail(
                f"Clustered {before_cluster - len(state.report.issues)} "
                "near-duplicate finding(s)"
            )
    active, suppressed = apply_suppressions(state.root, state.report.issues)
    state.report.issues = active
    state.report.suppressedIssues = suppressed
    if suppressed:
        state.prog.detail(
            f"Suppressions: {len(suppressed)} finding(s) "
            f"(ignore file / disable comments)"
        )
    state.report.summary = state.report.recount_summary()
    _attach_quality(
        state.report,
        heur_result=state.heur_result,
        files_scanned=state.fast_brain_file_count,
    )


def _align_finished_issues(state: ReviewRun) -> None:
    """Drop repeated notes, then put security categories in P1."""
    from repolens.bands import coerce_issue_bands
    from repolens.issue_hygiene import (
        disambiguate_repeated_titles,
        drop_llm_echoes,
        drop_overlapping_llm_notes,
        drop_phantom_files,
        drop_testing_denials,
        drop_unmeasured_mega_claims,
    )

    count = 0
    block = getattr(state.testing_result, "block", None)
    if block is not None:
        count = block.testCaseCount
    quality = state.report.quality
    mega = quality.megaFileCount if quality is not None else None
    issues = drop_phantom_files(state.report.issues, root=state.root)
    issues = drop_testing_denials(issues, test_case_count=count)
    issues = drop_unmeasured_mega_claims(issues, mega_file_count=mega)
    issues = drop_llm_echoes(issues)
    issues = drop_overlapping_llm_notes(issues)
    issues = disambiguate_repeated_titles(issues, root=state.root)
    state.report.issues = coerce_issue_bands(issues)
    state.report.issues = _attach_butterflies(state.report.issues, state.root)
    state.report.summary = state.report.recount_summary()
    from repolens.scanners.sca import sync_raw_total_findings

    sync_raw_total_findings(state.report)


def _attach_butterflies(issues: list, root) -> list:
    from repolens.graph.butterfly import butterfly_for_issue

    attached = []
    for issue in issues:
        path = root / issue.file
        try:
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            logging.getLogger(__name__).debug("no butterfly for %s", issue.file, exc_info=True)
            attached.append(issue)
            continue
        attached.append(butterfly_for_issue(issue, source))
    return attached


def _note_active_skip_paths(state: ReviewRun) -> None:
    skip_paths = list(state.skip_globs or state.cfg.deep.skip_paths)
    if not skip_paths:
        return
    gap = "Skipped paths: " + ", ".join(skip_paths)
    if gap not in state.report.durabilityGaps:
        state.report.durabilityGaps = list(state.report.durabilityGaps) + [gap]


def _write_finished_report(state: ReviewRun) -> ReviewResult:
    from repolens.changeset import tag_findings_for_changeset

    if state.git_diff_requested:
        paths = state.git_diff_paths
        if paths is None:
            paths = state.git_changed_paths or []
        paths = list(paths)
        tag_findings_for_changeset(state.report.issues, paths)
        tag_findings_for_changeset(
            [row.issue for row in state.report.suppressedIssues],
            paths,
        )
    _attach_complexity(state.report, state.complexity_result, state.cfg)
    stamp_hotspot_importers(state.report, state.graph_result, state.root)
    _attach_testing(state.report, state.testing_result)
    _align_finished_issues(state)
    _build_finished_provenance(state)
    _note_active_skip_paths(state)
    _apply_verify_and_consistency(state)
    from repolens.scanners.sca import sync_raw_total_findings

    sync_raw_total_findings(state.report)
    return _persist_finished_artifacts(state)
