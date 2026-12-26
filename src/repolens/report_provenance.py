"""Provenance section of a gate report.

``repolens.report_sections`` re-exports ``_render_provenance_section``.
"""

from __future__ import annotations

import shlex

from repolens.schema import FindingReport


def _md_inline_or_fence(label: str, value: str) -> str:
    """Inline span, or a fenced block when a backtick would break the span.

    JSON provenance keeps ``command`` and ``expandedArgv`` as strings. Only
    the Markdown rendering changes.
    """
    if "`" in value or "\n" in value:
        return f"- **{label}**:\n\n```text\n{value}\n```"
    return f"- **{label}**: `{value}`"


def _provenance_identity_lines(prov) -> list[str]:
    lines = _provenance_source_lines(prov)
    lines.extend(_provenance_run_lines(prov))
    return lines


def _provenance_source_lines(prov) -> list[str]:
    lines: list[str] = []
    if prov.repoLensVersion:
        lines.append(f"- **RepoLens**: `{prov.repoLensVersion}`")
    if prov.reviewedPath:
        lines.append(f"- **Reviewed path**: `{prov.reviewedPath}`")
    from repolens.provenance_attest import source_value

    place = source_value(prov)
    if place:
        lines.append(f"- **Source**: `{place}`")
    if prov.gitBranch:
        lines.append(f"- **Branch**: `{prov.gitBranch}`")
    if prov.gitSha:
        lines.append(f"- **Commit**: `{prov.gitSha}`")
    if prov.dirtyTree is True:
        lines.append(
            "- **Dirty tree**: yes (uncommitted changes; not a clean tagged commit)"
        )
    elif prov.dirtyTree is False:
        lines.append("- **Dirty tree**: no")
    if prov.provider or prov.model:
        lines.append(f"- **Model**: `{prov.provider or 'n/a'}` / `{prov.model or 'n/a'}`")
    return lines


def _provenance_run_lines(prov) -> list[str]:
    lines: list[str] = []
    if prov.scannerTools:
        lines.append(f"- **Scanners**: {', '.join(prov.scannerTools)}")
    if prov.skipPaths:
        lines.append(f"- **Skipped paths**: {', '.join(prov.skipPaths)}")
    if prov.scannedKinds:
        lines.append(f"- **Scanned kinds**: {', '.join(prov.scannedKinds)}")
    if prov.redactedSecretSpans:
        lines.append(
            f"- **Secrets masked before the model**: {prov.redactedSecretSpans} span(s), "
            "replaced with `[REDACTED_BY_REPOLENS]`"
        )
    if prov.scannerDigests:
        digest = ", ".join(f"{k}={v}" for k, v in sorted(prov.scannerDigests.items()))
        lines.append(f"- **Scanner digests**: `{digest}`")
    if prov.promptTemplateHash:
        lines.append(f"- **Prompt template**: `{prov.promptTemplateHash}`")
    for pass_name, digest in sorted(prov.dspyInstructionHash.items()):
        lines.append(f"- **DSPy instruction {pass_name}**: `{digest}`")
    if prov.journalTipHash:
        lines.append(f"- **Journal tip**: `{prov.journalTipHash}`")
    if prov.command:
        lines.append(_md_inline_or_fence("Command", prov.command))
    if prov.expandedArgv:
        lines.append(_md_inline_or_fence("Expanded argv", shlex.join(prov.expandedArgv)))
    if prov.pythonPeakRssBytes is not None:
        from repolens.memory_sample import format_peak_rss

        label = format_peak_rss(prov.pythonPeakRssBytes).split(": ", 1)[1]
        lines.append(f"- **Python process peak RSS**: `{label}`")
    if prov.pythonRssNote:
        lines.append(f"- **Python RSS note**: {prov.pythonRssNote}")
    if prov.passTimings:
        from repolens.pipeline.pass_timing import format_pass_timing

        lines.extend(format_pass_timing(row) for row in prov.passTimings)
    return lines


def _provenance_triage_lines(prov) -> list[str]:
    lines = [
        f"- **Triage routing**: {'on' if prov.triageRouting else 'off'}",
        (
            f"- **LLM bypassed**: {'yes' if prov.llmBypassed else 'no'}"
            + (f" (hits: {prov.triageHits})" if prov.triageRouting else "")
        ),
    ]
    if prov.failOnScannerOnly:
        lines.append("- **Fail-on gate**: scanner findings only")
    lines.extend(f"- {note}" for note in prov.notes)
    return lines


def _render_provenance_section(report: FindingReport) -> list[str]:
    """Phase 6.3 CI provenance / triage outcome."""
    prov = report.provenance
    if prov is None and not report.llmBypassed and report.triageHits is None:
        return []
    lines: list[str] = ["## Provenance", ""]
    if prov is not None:
        lines.extend(_provenance_identity_lines(prov))
        lines.extend(_provenance_triage_lines(prov))
    else:
        lines.append(f"- **LLM bypassed**: {'yes' if report.llmBypassed else 'no'}")
    lines.append("")
    return lines


