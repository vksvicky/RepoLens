"""Parse RepoLens markdown gate reports back into FindingReport (bootstrap)."""

from __future__ import annotations

import logging
import re
from datetime import UTC
from pathlib import Path

from repolens.schema import FindingReport, Issue, Severity, Summary

_COUNTS_RE = re.compile(
    r"\*\*Counts:\*\*\s*Critical\s+(\d+)\s*·\s*High\s+(\d+)\s*·\s*"
    r"Medium\s+(\d+)\s*·\s*Low\s+(\d+)",
    re.IGNORECASE,
)
_CONF_RE = re.compile(
    r"\*\*(?:Gate confidence|Checklist coverage):\*\*\s*(\d+)%"
)
_ISSUE_HEAD_RE = re.compile(
    r"^### (?:\[P[123]\] )?\[(CRITICAL|HIGH|MEDIUM|LOW)\] (.+)$"
    r"|^### (Security|Reliability|Architecture) · (Critical|High|Medium|Low) · (.+)$",
    re.MULTILINE,
)
_META_RE = re.compile(
    r"^`(?P<file>[^`]+):(?P<line>\d+)` · (?:Review note|Confirmed)"
    r"(?: \([^)]+\))? · (?P<category>\S+)(?: · `[^`]+`)?",
    re.MULTILINE,
)
_WHY_RE = re.compile(r"^Why: (?P<text>.*)$", re.MULTILINE)
_IMPACT_LINE_RE = re.compile(r"^Impact: (?P<text>.*)$", re.MULTILINE)
_FIX_LINE_RE = re.compile(
    r"^Fix: (?P<fix>.*?)(?: \((?P<timing>immediately|before launch|"
    r"after launch|if time permits)\))?\.?$",
    re.MULTILINE,
)
_TITLE_SUFFIXES = (
    " — New / touched in this diff",
    " — Pre-existing baseline",
)
_FIELD_RE = re.compile(
    r"^- \*\*(Priority|Band|File|Line|Category|Explanation|Impact|"
    r"Recommended fix|Fix timing|OWASP|CWE|Code example):\*\*\s*(.*)$",
    re.MULTILINE,
)
_SKIP_MARKERS = (
    "LLM skipped",
    "no prior LLM snapshot",
    "n/a (LLM skipped",
    "LLM: skipped",
)


def _extract_code_example(block: str) -> str:
    marker = "- **Code example:**"
    idx = block.find(marker)
    if idx < 0:
        return ""
    rest = block[idx + len(marker) :]
    fence_open = re.search(r"`{3,}[^\n]*\n", rest)
    if not fence_open:
        return rest.strip().strip("`")
    after = rest[fence_open.end() :]
    close = re.search(r"\n`{3,}[ \t]*\n?", after)
    if not close:
        return after.strip()
    return after[: close.start()].strip()


def _plain_title(title: str) -> str:
    for suffix in _TITLE_SUFFIXES:
        if title.endswith(suffix):
            return title[: -len(suffix)].strip()
    return title.strip()


def _compact_fields(section: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    meta = _META_RE.search(section)
    if meta:
        fields["file"] = meta.group("file")
        fields["line"] = meta.group("line")
        fields["category"] = meta.group("category")
    why = _WHY_RE.search(section)
    if why:
        fields["explanation"] = why.group("text").strip()
    impact = _IMPACT_LINE_RE.search(section)
    if impact:
        fields["impact"] = impact.group("text").strip()
    fix = _FIX_LINE_RE.search(section)
    if fix:
        fields["recommended fix"] = fix.group("fix").strip()
        timing = fix.group("timing")
        if timing:
            fields["fix timing"] = timing
    return fields


def _field_map(block: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for match in _FIELD_RE.finditer(block):
        key = match.group(1).strip().lower()
        if key == "code example":
            continue
        val = match.group(2).strip()
        fields[key] = val
    code = _extract_code_example(block)
    if code and not code.startswith("_MISSING"):
        fields["code example"] = code
    return fields


_SECTION_STOPPERS = (
    "\n## P1",
    "\n## P2",
    "\n## P3",
    "\n## Security",
    "\n## Reliability",
    "\n## Architecture",
    "\n## Automated scanners",
    "\n## Plan to fix",
    "\n## Durability",
    "\n## Coverage",
    "\n## Checklist",
    "\n## Review questions",
    "\n## Theme",
    "\n## Disclaimer",
)
_BAND_TO_PRIORITY = {
    "security": "P1",
    "reliability": "P2",
    "architecture": "P3",
}
_PRIORITIES = {"P1", "P2", "P3"}
_FIX_TIMINGS = {
    "immediately",
    "before launch",
    "after launch",
    "if time permits",
}
_PLACEHOLDER_CODE = "# example missing from imported report\npass"


def _section_until_stopper(section: str) -> str:
    for stopper in _SECTION_STOPPERS:
        idx = section.find(stopper)
        if idx != -1:
            return section[:idx]
    return section


def _parsed_line(fields: dict[str, str]) -> int:
    try:
        line = int(fields.get("line", "1") or "1")
    except ValueError:
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return 1
    return line if line >= 1 else 1


def _normalized_impact_and_code(sev: Severity, impact: str, code: str) -> tuple[str, str]:
    if impact in {"_n/a_", "n/a"}:
        impact = ""
    if code.startswith("_MISSING"):
        code = _PLACEHOLDER_CODE
    if sev not in {Severity.CRITICAL, Severity.HIGH}:
        return impact, code
    if not impact.strip():
        impact = "See explanation (imported from prior markdown report)."
    if not code.strip():
        code = _PLACEHOLDER_CODE
    return impact, code


def _imported_issue(
    sev: Severity,
    title: str,
    section: str,
    *,
    band: str = "",
) -> Issue | None:
    fields = _compact_fields(section)
    fields.update(_field_map(section))
    priority = fields.get("priority", "")
    if priority not in _PRIORITIES:
        named = band or fields.get("band", "")
        priority = _BAND_TO_PRIORITY.get(named.strip().lower(), "P3")
    timing = fields.get("fix timing", "before launch")
    if timing not in _FIX_TIMINGS:
        timing = "before launch"
    impact, code = _normalized_impact_and_code(
        sev, fields.get("impact", ""), fields.get("code example", "")
    )
    file_raw = fields.get("file", "unknown").strip("`")
    try:
        return Issue(
            severity=sev,
            priority=priority,  # type: ignore[arg-type]
            category=fields.get("category", "imported") or "imported",
            file=file_raw or "unknown",
            line=_parsed_line(fields),
            title=title,
            explanation=fields.get("explanation", "") or title,
            impact=impact,
            recommendedFix=fields.get("recommended fix", "") or "See prior report",
            codeExample=code,
            fixTiming=timing,  # type: ignore[arg-type]
            owasp=fields.get("owasp") or None,
            cwe=fields.get("cwe") or None,
        )
    except Exception:  # noqa: BLE001 — skip malformed issue blocks
        logging.getLogger(__name__).debug("handled expected error", exc_info=True)
        return None


def parse_markdown_report(text: str) -> FindingReport | None:
    """Best-effort parse of a RepoLens markdown report. None if unusable."""
    if any(m in text for m in _SKIP_MARKERS) and _ISSUE_HEAD_RE.search(text) is None:
        return None

    conf_m = _CONF_RE.search(text)
    confidence = int(conf_m.group(1)) if conf_m else 50

    issues: list[Issue] = []
    heads = list(_ISSUE_HEAD_RE.finditer(text))
    for i, head in enumerate(heads):
        start = head.end()
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        section = _section_until_stopper(text[start:end])
        if head.group(1) is not None:
            severity = Severity(head.group(1))
            title = _plain_title(head.group(2))
            band = ""
        else:
            band = head.group(3)
            severity = Severity(head.group(4).upper())
            title = _plain_title(head.group(5))
        issue = _imported_issue(severity, title, section, band=band)
        if issue is not None:
            issues.append(issue)

    if not issues:
        return None

    # Prefer parsed issues over header counts when they disagree
    report = FindingReport(
        confidence=confidence,
        summary=Summary(),
        issues=issues,
        llmCompleted=True,
        llmSkipped=False,
        durabilityGaps=[
            "Imported from prior markdown gate report (bootstrap until next fresh LLM)."
        ],
    )
    report.summary = report.recount_summary()
    counts = _COUNTS_RE.search(text)
    if counts:
        # Keep recount; header is informational only
        _ = counts
    return report


def bootstrap_markdown_from_out_dir(
    out_dir: Path | None,
) -> tuple[FindingReport, str, str, Path] | None:
    """Pick the markdown report with the most findings (not newest empty skip)."""
    if out_dir is None or not out_dir.is_dir():
        return None
    best: tuple[int, float, FindingReport, Path] | None = None
    for path in out_dir.glob("gate_review_report_*.md"):
        if path.name.endswith(".bak") or ".bak-" in path.name:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        parsed = parse_markdown_report(text)
        if parsed is None or not parsed.issues:
            continue
        n = len(parsed.issues)
        mtime = path.stat().st_mtime
        if best is None or n > best[0] or (n == best[0] and mtime > best[1]):
            best = (n, mtime, parsed, path)
    if best is None:
        return None
    _, mtime, report, path = best
    from datetime import datetime

    saved_at = datetime.fromtimestamp(mtime, tz=UTC).isoformat()
    return report, saved_at, "", path
