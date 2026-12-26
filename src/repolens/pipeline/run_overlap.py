"""Scanner progress and the overlap with Fast Brain."""

from __future__ import annotations


def _scan_while_talking(state, run_scanners) -> None:
    """Run the scanners and keep a line on screen until the last one returns."""
    import threading

    pending = list(state.tools)
    lock = threading.Lock()

    def on_finished(tool: str, elapsed: float) -> None:
        with lock:
            if tool in pending:
                pending.remove(tool)
        state.prog.phase(f"Scanners: {tool} finished ({elapsed}s)")

    def status() -> str:
        from repolens.scanners.runner import still_running

        with lock:
            return still_running(list(state.tools), set(pending))

    with state.prog.waiting(
        f"Scanners: running {', '.join(state.tools)}…",
        status_fn=status,
        live=True,
    ):
        state.scanner_secrets = []
        state.scanner_runs, state.scanner_issues, state.scanner_gaps = run_scanners(
            state.root,
            state.tools,
            on_finished=on_finished,
            skip_paths=list(state.skip_globs or state.cfg.deep.skip_paths),
            secrets_out=state.scanner_secrets,
        )


def _overlap_scanners_and_fast_brain(state, *, postprocess, supply, fast_brain) -> None:
    """Run scanner postprocess and Fast Brain together.

    Supply chain starts only after the scanner call returns, so a second Trivy
    does not share the pool with the first. Both sides are joined before the
    caller continues. An error on one side waits for the other, then surfaces
    on this thread.
    """
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="repolens-fast-brain") as pool:
        fast_future = pool.submit(fast_brain, state)
        scanner_error: BaseException | None = None
        try:
            postprocess(state)
            supply(state)
        except BaseException as exc:
            scanner_error = exc
        fast_error: BaseException | None = None
        try:
            fast_future.result()
        except BaseException as exc:
            fast_error = exc
    if scanner_error is not None:
        raise scanner_error
    if fast_error is not None:
        raise fast_error


