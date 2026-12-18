# src/repolens/sarif_import.py
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote, urlparse

from repolens.schema import CodeFlowStep, Issue, ScannerRun, Severity
from repolens.url_hygiene import strip_url_userinfo

_LEVEL = {
    "error": Severity.HIGH,
    "high": Severity.HIGH,
    "warning": Severity.MEDIUM,
    "note": Severity.LOW,
    "none": Severity.LOW,
}

_URI_BASE_PREFIXES = ("%SRCROOT%/", "%PROJECTROOT%/", "%SRCROOT%", "%PROJECTROOT%")
MAX_CODE_FLOW_STEPS = 12
_STEP_MESSAGE_CHARS = 200


class SarifImportError(Exception):
    """Hard-fail when ``--require-sarif-import`` and a path is missing/unreadable."""


@dataclass(frozen=True)
class SarifImportResult:
    tool_name: str
    issues: list[Issue]
    skipped: int
    detail: str = ""


def _strip_uri_base_prefix(raw: str) -> str:
    text = raw.strip()
    upper = text.upper()
    for prefix in _URI_BASE_PREFIXES:
        if upper.startswith(prefix.upper()):
            return text[len(prefix) :].lstrip("/")
    return text


_DRIVE_COLON_INDEX = 2


RUNTIME_FILE = "(runtime)"


def _norm_uri_to_rel(uri: str, *, root: Path) -> str | None:
    raw = _strip_uri_base_prefix((uri or "").strip())
    if not raw:
        return None
    if "://" in raw:
        scheme = urlparse(raw).scheme.lower()
        if scheme not in {"", "file"}:
            return None
    if raw.startswith("file:"):
        parsed = urlparse(raw)
        raw = unquote(parsed.path)
        # Windows file:///C:/... → path may start with /C:/
        if raw.startswith("/") and len(raw) > _DRIVE_COLON_INDEX and raw[_DRIVE_COLON_INDEX] == ":":
            raw = raw[1:]
    path = Path(raw)
    root_res = root.resolve()
    if path.is_absolute():
        try:
            rel = path.resolve().relative_to(root_res)
        except ValueError:
            logging.getLogger(__name__).debug("handled expected error", exc_info=True)
            return None
    else:
        rel = PurePosixPath(raw.replace("\\", "/"))
        if ".." in rel.parts:
            return None
        candidate = (root_res / Path(*rel.parts)).resolve()
        try:
            candidate.relative_to(root_res)
        except ValueError:
            logging.getLogger(__name__).debug("handled expected error", exc_info=True)
            return None
        rel = candidate.relative_to(root_res)
    out = rel.as_posix().lstrip("./")
    return out or None


def _runtime_url(uri: str) -> str | None:
    text = (uri or "").strip()
    if urlparse(text).scheme.lower() not in {"http", "https"}:
        return None
    return strip_url_userinfo(text)


def _message(result: dict[str, Any]) -> str:
    msg = result.get("message") or {}
    if isinstance(msg, dict):
        return str(msg.get("text") or msg.get("markdown") or "").strip()
    return str(msg).strip()


def _rule_id(result: dict[str, Any]) -> str:
    nested = result.get("rule")
    nested_id = nested.get("id") if isinstance(nested, dict) else None
    return str(result.get("ruleId") or nested_id or "rule")


def _level(result: dict[str, Any]) -> Severity:
    level = str(result.get("level") or "warning").lower()
    return _LEVEL.get(level, Severity.MEDIUM)


def _region_line(loc: dict[str, Any]) -> int:
    region = (loc.get("physicalLocation") or {}).get("region") or {}
    line = int(region.get("startLine") or 1)
    return max(line, 1)


def _snippet(loc: dict[str, Any]) -> str:
    region = (loc.get("physicalLocation") or {}).get("region") or {}
    snip = region.get("snippet") or {}
    if isinstance(snip, dict):
        return str(snip.get("text") or "").strip()
    return ""


def _omission_note(count: int) -> str:
    noun = "step" if count == 1 else "steps"
    return f"{count} {noun} omitted"


def _cap_code_flow(steps: list[CodeFlowStep]) -> list[CodeFlowStep]:
    if len(steps) <= MAX_CODE_FLOW_STEPS:
        return steps
    head = MAX_CODE_FLOW_STEPS - 2
    omitted = len(steps) - head - 1
    note = CodeFlowStep(message=_omission_note(omitted), omitted=omitted)
    return [*steps[:head], note, steps[-1]]


def _first_thread_locations(result: dict[str, Any]) -> list[dict[str, Any]]:
    flows = result.get("codeFlows")
    if not isinstance(flows, list) or not flows or not isinstance(flows[0], dict):
        return []
    threads = flows[0].get("threadFlows")
    if not isinstance(threads, list) or not threads or not isinstance(threads[0], dict):
        return []
    locations = threads[0].get("locations")
    if not isinstance(locations, list):
        return []
    return [item for item in locations if isinstance(item, dict)]


def _step_message(item: dict[str, Any], location: dict[str, Any]) -> str:
    for source in (item, location):
        msg = source.get("message")
        if isinstance(msg, dict):
            text = str(msg.get("text") or msg.get("markdown") or "").strip()
        elif msg:
            text = str(msg).strip()
        else:
            text = ""
        if text:
            flat = " ".join(text.split())
            return flat[:_STEP_MESSAGE_CHARS]
    return ""


def _step_from_location(item: dict[str, Any], *, root: Path) -> CodeFlowStep | None:
    location = item.get("location")
    if not isinstance(location, dict):
        location = item if isinstance(item.get("physicalLocation"), dict) else None
    if not isinstance(location, dict):
        return None
    physical = location.get("physicalLocation") or {}
    uri = (physical.get("artifactLocation") or {}).get("uri") or ""
    rel = _norm_uri_to_rel(str(uri), root=root)
    if rel is None:
        return None
    return CodeFlowStep(
        file=rel,
        line=_region_line(location),
        message=_step_message(item, location),
    )


def _code_flow(result: dict[str, Any], *, root: Path) -> list[CodeFlowStep]:
    steps = [
        step
        for item in _first_thread_locations(result)
        if (step := _step_from_location(item, root=root)) is not None
    ]
    return _cap_code_flow(steps)


def _first_location(result: dict[str, Any]) -> dict[str, Any] | None:
    locations = result.get("locations") or []
    if not locations or not isinstance(locations[0], dict):
        return None
    return locations[0]


def _high_impact(tool_name: str, rule_id: str, message: str, snippet: str) -> tuple[str, str]:
    impact = f"Imported {tool_name} finding ({rule_id}); confirm exploitability in this codebase."
    code = f"# Address {tool_name} / {rule_id}\n# {message[:200]}\n"
    if snippet:
        code += f"# snippet: {snippet[:120]}\n"
    return impact, code


def _issue_from_sarif_result(
    result: dict[str, Any],
    *,
    root: Path,
    tool_name: str,
    path_name: str,
) -> Issue | None:
    loc0 = _first_location(result)
    if loc0 is None:
        return None
    uri = ((loc0.get("physicalLocation") or {}).get("artifactLocation") or {}).get("uri") or ""
    rule_id = _rule_id(result)
    runtime = _runtime_url(str(uri))
    if runtime is not None:
        rel = RUNTIME_FILE
        line = 1
        title = f"{tool_name}: {rule_id} ({runtime})"
    else:
        rel = _norm_uri_to_rel(str(uri), root=root)
        if rel is None:
            return None
        line = _region_line(loc0)
        title = f"{tool_name}: {rule_id}"
    severity = _level(result)
    message = _message(result) or rule_id
    snippet = _snippet(loc0)
    serious = severity in {Severity.CRITICAL, Severity.HIGH}
    impact, code = ("", "")
    if serious:
        impact, code = _high_impact(tool_name, rule_id, message, snippet)
    return Issue(
        severity=severity,
        priority="P1" if serious else "P2",
        category=f"sarif.{tool_name}".replace(" ", "_")[:80],
        file=rel,
        line=line,
        title=title,
        runtimeUrl=runtime,
        explanation=message,
        impact=impact,
        recommendedFix=f"Remediate per {tool_name} rule `{rule_id}`, then re-scan.",
        codeExample=code,
        fixTiming="before launch" if serious else "if time permits",
        source="scanner",
        anchorQuote=snippet or None,
        evidenceSources=[f"sarif:{tool_name}", path_name],
        codeFlow=_code_flow(result, root=root),
    )


def _issues_from_run(
    run: dict[str, Any], *, root: Path, path_name: str
) -> tuple[str, list[Issue], int]:
    driver = (run.get("tool") or {}).get("driver") or {}
    tool_name = str(driver.get("name") or "sarif")
    issues: list[Issue] = []
    skipped = 0
    for result in run.get("results") or []:
        if not isinstance(result, dict):
            skipped += 1
            continue
        issue = _issue_from_sarif_result(
            result, root=root, tool_name=tool_name, path_name=path_name
        )
        if issue is None:
            skipped += 1
            continue
        issues.append(issue)
    return tool_name, issues, skipped


def _required_sarif_error(path: Path, exc: Exception) -> list[SarifImportResult]:
    raise SarifImportError(f"SARIF import required but unreadable: {path}: {exc}") from exc


def load_sarif_issues(path: Path, *, root: Path, require: bool = False) -> list[SarifImportResult]:
    if require and not path.is_file():
        raise SarifImportError(f"SARIF import required but missing: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return (
            _required_sarif_error(path, exc)
            if require
            else [SarifImportResult(tool_name="sarif", issues=[], skipped=0, detail=str(exc)[:300])]
        )

    runs = data.get("runs") if isinstance(data, dict) else None
    if not isinstance(runs, list) or not runs:
        return [SarifImportResult(tool_name="sarif", issues=[], skipped=0, detail="no runs")]

    out: list[SarifImportResult] = []
    for run in runs:
        if not isinstance(run, dict):
            continue
        tool_name, issues, skipped = _issues_from_run(run, root=root, path_name=path.name)
        out.append(SarifImportResult(tool_name=tool_name, issues=issues, skipped=skipped))
    return out or [SarifImportResult(tool_name="sarif", issues=[], skipped=0, detail="no runs")]


def load_many_sarif(
    paths: list[Path], *, root: Path, require: bool = False
) -> list[SarifImportResult]:
    merged: list[SarifImportResult] = []
    for p in paths:
        merged.extend(load_sarif_issues(p, root=root, require=require))
    return merged


def scanner_runs_from_imports(results: list[SarifImportResult]) -> list[ScannerRun]:
    return [
        ScannerRun(
            tool=f"sarif:{r.tool_name}",
            status="ran" if r.issues or not r.detail else "failed",
            findingCount=len(r.issues),
            detail=r.detail or (f"skipped {r.skipped}" if r.skipped else ""),
        )
        for r in results
    ]
