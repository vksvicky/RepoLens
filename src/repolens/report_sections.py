"""Markdown section renderers for gate reports.

Imported by ``repolens.report``. These functions may import ``repolens.report``
lazily so the package import does not cycle.
"""

from __future__ import annotations

import shlex

from repolens.schema import FindingReport, Issue, QualityScorecard, Severity


def _render_quality_scorecard_section(report: FindingReport) -> list[str]:
    q: QualityScorecard | None = report.quality
    if q is None:
        return []
    lines: list[str] = [
        "## Quality scorecard (Fast Brain)",
        "",
        "| Signal | Count |",
        "|--------|------:|",
        f"| Mega-files | {q.megaFileCount} |",
        f"| Deep nesting | {q.deepNestingCount} |",
        f"| Near-clone clusters | {q.nearCloneClusters} |",
        f"| Near-clone occurrences | {q.nearCloneOccurrences} |",
        f"| Near-clone findings emitted | {q.nearCloneFindingsEmitted} |",
        f"| Files scanned | {q.filesScanned} |",
        "",
        "| Signal | Principle lens |",
        "|--------|----------------|",
        "| Near-clone clusters | DRY |",
        "| Mega-files | KISS / SRP proxy |",
        "| Deep nesting | KISS |",
        "",
    ]
    for note in q.notes:
        lines.append(f"_{note}._")
        lines.append("")
    lines.append("_Deterministic DRY/KISS signals — not a SOLID/DRY/KISS certification._")
    lines.append("")
    return lines


def _render_complexity_section(report: FindingReport) -> list[str]:
    """Fast Brain cyclomatic + cognitive — Top-10 table (LLM detail is separate)."""
    block = report.complexity
    if block is None:
        return []
    lines: list[str] = [
        "## Complexity (Fast Brain)",
        "",
        "| Metric | Value |",
        "|--------|------:|",
        f"| Functions analysed | {block.functionsAnalysed} |",
        f"| Issues (above threshold) | {block.issueCount} |",
        f"| Max cyclomatic | {block.maxCyclomatic} |",
        f"| Max cognitive | {block.maxCognitive} |",
        f"| P95 cyclomatic | {block.p95Cyclomatic} |",
        f"| P95 cognitive | {block.p95Cognitive} |",
        "",
    ]
    if block.hotspots:
        lines.extend(
            [
                "### Top complexity hotspots",
                "",
                "| File | Function | Line | Cyclomatic | Cognitive |",
                "|------|----------|-----:|----------:|----------:|",
            ]
        )
        for h in block.hotspots:
            lines.append(
                f"| `{h.file}` | `{h.function}` | {h.line} | {h.cyclomatic} | {h.cognitive} |"
            )
        lines.append("")
    for note in block.notes:
        lines.append(f"_{note}._")
        lines.append("")
    lines.append(
        "_Deterministic McCabe + cognitive complexity — not a Sonar server "
        "or architecture certification. LLM refactor detail is capped separately "
        "(default top 5)._"
    )
    lines.append("")
    return lines


def _changed_without_tests(report: FindingReport) -> int | None:
    block = report.whatBreaks
    if not isinstance(block, dict) or "callersWithoutTests" not in block:
        return None
    callout = block.get("callersWithoutTests") or []
    return len(callout)


def _render_testing_inventory_section(report: FindingReport) -> list[str]:
    block = report.testing
    if block is None:
        return []
    lines: list[str] = [
        "## Testing inventory (Fast Brain)",
        "",
        "| Signal | Value |",
        "|--------|------:|",
        f"| Test files | {block.testFileCount} |",
        f"| Test cases | {block.testCaseCount} |",
        f"| Production functions | {block.productionFunctionCount} |",
        f"| Ratio (tests/production function) | {block.testsPerProductionFunction} |",
    ]
    if block.lineCoveragePercent is not None:
        lines.append(f"| Line coverage | {block.lineCoveragePercent}% |")
    gap = _changed_without_tests(report)
    if gap is not None:
        lines.append(f"| Changed with callers, no importing test | {gap} |")
    lines.extend(
        [
            "",
            "_Counts test **functions/cases** (Python `ast`), not file-only ratios. "
            "Line coverage is read from a coverage report already in the tree. "
            "This review does not measure it._",
            "",
        ]
    )
    if gap:
        lines.extend(
            [
                "Those changed files are listed under What breaks.",
                "",
            ]
        )
    for note in block.notes:
        lines.append(f"_{note}._")
        lines.append("")
    return lines


_LICENSE_PREVIEW = 40


def _render_supply_chain_section(report: FindingReport) -> list[str]:
    """Phase 6.2 SBOM / license inventory (scanner-owned)."""
    sc = report.supplyChain
    if sc is None:
        return []
    lines: list[str] = ["## Supply chain", ""]
    if sc.sbomPath:
        fmt = f" ({sc.sbomFormat})" if sc.sbomFormat else ""
        lines.append(f"- **SBOM**{fmt}: `{sc.sbomPath}`")
    if sc.licenses:
        preview = ", ".join(sc.licenses[:_LICENSE_PREVIEW])
        extra = len(sc.licenses) - _LICENSE_PREVIEW
        more = f" (+{extra} more)" if extra > 0 else ""
        lines.append(f"- **Licenses observed**: {preview}{more}")
    for note in sc.notes:
        lines.append(f"- {note}")
    if len(lines) == 2:
        lines.append("_No SBOM or license summary produced._")
    lines.append("")
    return lines


def _change_set_count_lines(block: object) -> list[str]:
    """Git paths are the diff. The model pack may also name neighbours."""
    path_count = getattr(block, "pathCount", 0)
    git_count = getattr(block, "gitPathCount", None)
    if git_count is not None and git_count != path_count:
        return [
            f"- **Git paths:** {git_count}",
            (
                f"- **Model pack paths:** {path_count} "
                "(git paths plus files that import them or that they import)"
            ),
        ]
    return [f"- **Git paths:** {path_count}"]


def _render_change_set_section(report: FindingReport) -> list[str]:
    """#16: Slow Brain git change-set scope."""
    block = getattr(report, "changeSet", None)
    if block is None:
        return []
    lines: list[str] = [
        "## Change-set scope",
        "",
        (
            f"- **Base:** `{block.base}`"
            if block.base
            else "- **Base:** _(worktree / auto — no merge-base resolved)_"
        ),
        *_change_set_count_lines(block),
        f"- **Note:** {block.note}",
        "",
    ]
    if block.paths:
        lines.append("Paths (capped list):")
        lines.append("")
        for p in block.paths:
            lines.append(f"- `{p}`")
        if block.pathCount > len(block.paths):
            lines.append(f"- _…and {block.pathCount - len(block.paths)} more_")
        lines.append("")
    return lines


def _import_graph_intro(block: object) -> str:
    groups = int(getattr(block, "cycleCount", 0))
    modules = int(getattr(block, "moduleCount", 0))
    packages = int(getattr(block, "packageCount", 0))
    package_word = "package" if packages == 1 else "packages"
    census = f"{modules} modules in {packages} {package_word}"
    if groups <= 0:
        return (
            f"This tree has no cycle groups. {census}. "
            "Cyclicity is how tangled a cycle group is, and zero is not a "
            "certification of the architecture."
        )
    noun = "cycle group" if groups == 1 else "cycle groups"
    return (
        f"This tree has {groups} {noun}. {census}. "
        "A cycle group is modules that import each other. "
        "Cyclicity is how tangled those groups are. "
        "This count is not a certification of the architecture."
    )


def _render_import_graph_section(report: FindingReport) -> list[str]:
    """The five-row import census. A cycle cut, when stored, follows the table."""
    block = report.graph
    if block is None:
        return []
    groups = block.cycleCount
    lines: list[str] = [
        "## Module dependencies",
        "",
        _import_graph_intro(block),
        "",
        "| Metric | Value |",
        "|--------|------:|",
        f"| Status | {block.status} |",
        f"| Packages | {block.packageCount} |",
        f"| Modules | {block.moduleCount} |",
        f"| Cycle groups | {groups} |",
        f"| Cyclicity | {block.cyclicity} |",
        "",
    ]
    cut = report.cycleCut
    if isinstance(cut, dict) and cut.get("edges"):
        lines.extend(
            [
                "One candidate cut. The architecture still chooses which edge to break.",
                "",
            ]
        )
    return lines


def _md_inline_or_fence(label: str, value: str) -> str:
    """Inline span, or a fenced block when a backtick would break the span.

    JSON provenance keeps ``command`` and ``expandedArgv`` as strings. Only
    the Markdown rendering changes.
    """
    if "`" in value or "\n" in value:
        return f"- **{label}**:\n\n```text\n{value}\n```"
    return f"- **{label}**: `{value}`"


def _provenance_identity_lines(prov) -> list[str]:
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
    if prov.scannerTools:
        lines.append(f"- **Scanners**: {', '.join(prov.scannerTools)}")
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


def _render_verification_section(report: FindingReport) -> list[str]:
    """Grounded vs Suspect Critical/High findings after verify_findings."""
    from repolens.schema import Severity

    grounded = [
        i
        for i in report.issues
        if i.verificationStatus == "grounded" and i.severity in {Severity.CRITICAL, Severity.HIGH}
    ]
    suspect = [
        i
        for i in report.issues
        if i.verificationStatus == "suspect" and i.severity in {Severity.CRITICAL, Severity.HIGH}
    ]
    if not grounded and not suspect:
        return []
    lines: list[str] = ["## Verification", ""]
    if grounded:
        lines.append("### Grounded")
        lines.append("")
        for issue in grounded:
            lines.append(f"- **{issue.title}** (`{issue.file}:{issue.line}`)")
        lines.append("")
    if suspect:
        lines.append("### Suspect / Unverified")
        lines.append("")
        lines.append(
            "_These Critical/High rows lowered gate confidence; re-check before shipping._"
        )
        lines.append("")
        for issue in suspect:
            lines.append(f"- **{issue.title}** (`{issue.file}:{issue.line}`)")
        lines.append("")
    return lines


def _render_suppressed_section(report: FindingReport) -> list[str]:
    """Phase 6.7: audit list of findings excluded from gates/SARIF."""
    rows = report.suppressedIssues
    if not rows:
        return []
    lines: list[str] = [
        "## Suppressed",
        "",
        "_Excluded from fail-on and SARIF; kept here for audit._",
        "",
    ]
    for row in rows:
        issue = row.issue
        sid = f" `{issue.stableId}`" if issue.stableId else ""
        note = f" — {row.note}" if row.note else ""
        lines.append(
            f"- **{issue.title}**{_diff_suffix(issue)} (`{issue.file}:{issue.line}`){sid} — "
            f"{row.mechanism} / `{row.reason}`{note}"
        )
    lines.append("")
    return lines


def _diff_suffix(issue: Issue) -> str:
    status = issue.diffStatus
    if status == "new" or issue.introducedInDiff is True:
        return " — New / touched in this diff"
    if status == "baseline" or issue.introducedInDiff is False:
        return " — Pre-existing baseline"
    return ""


def _kind_label(issue: Issue) -> str:
    if issue.source == "llm":
        return "Review note"
    return "Confirmed"


def _path_lines(issue: Issue) -> list[str]:
    if not issue.codeFlow:
        return []
    lines = ["", "- **Path:**", ""]
    for index, step in enumerate(issue.codeFlow, start=1):
        if step.omitted:
            lines.append(f"{index}. {step.message}")
            continue
        detail = f" — {step.message}" if step.message else ""
        lines.append(f"{index}. `{step.file}:{step.line}`{detail}")
    lines.append("")
    return lines


def _render_issue(issue: Issue) -> list[str]:
    from repolens.report import render_code_example_fenced
    from repolens.report_brief import area_name

    block = [
        f"### [{issue.priority}] [{issue.severity.value}] {issue.title}{_diff_suffix(issue)}",
        f"- **Kind:** {_kind_label(issue)}",
        f"- **Priority:** {issue.priority} ({area_name(issue.priority)})",
        f"- **File:** `{issue.file}`",
        f"- **Line:** {issue.line}",
        f"- **Category:** {issue.category}",
    ]
    if issue.stableId:
        block.append(
            f"- **Fingerprint:** `{issue.stableId}` "
            "(prefer for `explain` / ignore)"
        )
    if issue.runId:
        block.append(
            f"- **Occurrence:** `{issue.runId}` "
            "(this report only; also works with `explain`)"
        )
    if issue.source:
        block.append(f"- **Source:** {issue.source}")
    if issue.locationVerified is False:
        block.append(
            "- **Location:** unverified — omitted from SARIF "
            "(provide a resolvable `anchorQuote` or use scanner evidence)"
        )
    elif issue.locationVerified is True:
        block.append("- **Location:** verified (SARIF-eligible)")
    block.extend(
        [
            f"- **Explanation:** {issue.explanation}",
            *_path_lines(issue),
            f"- **Impact:** {issue.impact or '_n/a_'}",
            f"- **Recommended fix:** {issue.recommendedFix}",
            f"- **Fix timing:** {issue.fixTiming}",
        ]
    )
    if issue.owasp:
        block.append(f"- **OWASP:** {issue.owasp}")
    if issue.cwe:
        block.append(f"- **CWE:** {issue.cwe}")
    if issue.packageName or issue.advisoryId:
        pkg_bits = []
        if issue.packageName:
            pkg_bits.append(f"`{issue.packageName}`")
        if issue.installedVersion:
            pkg_bits.append(f"installed `{issue.installedVersion}`")
        if issue.fixedVersion:
            pkg_bits.append(f"fixed `{issue.fixedVersion}`")
        if issue.advisoryId:
            pkg_bits.append(f"advisory `{issue.advisoryId}`")
        block.append(f"- **SCA (scanner):** {', '.join(pkg_bits)}")
    if issue.usageHint:
        label = {
            "referenced_in_source": "referenced in source",
            "no_reference_found": "no reference found in scanned source",
        }.get(issue.usageHint, issue.usageHint)
        block.append(
            f"- **Usage hint (not reachability):** {label}"
            + (f" — {issue.usageHintDetail}" if issue.usageHintDetail else "")
        )
    if issue.clusteredCount and issue.clusteredCount > 1:
        block.append(
            f"- **Clustered:** {issue.clusteredCount} near-duplicate finding(s) collapsed"
        )
    if issue.codeExample.strip():
        block.append("- **Code example:**")
        block.append("")
        block.extend(render_code_example_fenced(issue.codeExample))
    elif issue.severity in {Severity.CRITICAL, Severity.HIGH}:
        block.append("- **Code example:** _MISSING (invalid for Critical/High)_")
    return block
