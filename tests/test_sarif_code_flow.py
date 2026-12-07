"""Imported SARIF code paths."""

from __future__ import annotations

import json
from pathlib import Path

from repolens.sarif_import import (
    MAX_CODE_FLOW_STEPS,
    load_sarif_issues,
)
from repolens.schema import CodeFlowStep, FindingReport, Issue, Severity, Summary

FIXTURES = Path(__file__).parent / "fixtures" / "sarif"


def _location(uri: str, *, line: int = 1, uri_base: str | None = None) -> dict:
    artifact: dict = {"uri": uri}
    if uri_base is not None:
        artifact["uriBaseId"] = uri_base
    return {
        "physicalLocation": {
            "artifactLocation": artifact,
            "region": {"startLine": line},
        }
    }


def _finding(
    *,
    message: str,
    uri: str,
    level: str = "error",
    rule_id: str | None = None,
    rule: dict | None = None,
    line: int = 1,
    uri_base: str | None = None,
) -> dict:
    row: dict = {
        "level": level,
        "message": {"text": message},
        "locations": [_location(uri, line=line, uri_base=uri_base)],
    }
    if rule_id is not None:
        row["ruleId"] = rule_id
    if rule is not None:
        row["rule"] = rule
    return row


def _run(driver: str, *results: dict) -> dict:
    return {"tool": {"driver": {"name": driver}}, "results": list(results)}


def _sarif(*runs: dict) -> dict:
    return {"version": "2.1.0", "runs": list(runs)}


def _thread_step(uri: str, line: int, message: str = "") -> dict:
    location = _location(uri, line=line)
    if message:
        location["message"] = {"text": message}
    return {"location": location}


def _with_flow(finding: dict, steps: list[dict], *, extra_flows: list | None = None) -> dict:
    flows: list[dict] = [{"threadFlows": [{"locations": steps}]}]
    if extra_flows:
        flows.extend(extra_flows)
    row = dict(finding)
    row["codeFlows"] = flows
    return row


def _write_import(tmp_path: Path, payload: dict) -> list:
    path = tmp_path / "flow.sarif.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return load_sarif_issues(path, root=tmp_path)


def test_code_flow_keeps_steps_inside_the_repo(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    finding = _with_flow(
        _finding(rule_id="null-deref", level="error", message="null", uri="src/a.c", line=40),
        [
            _thread_step("src/a.c", 10, "value is null"),
            {"message": {"text": "from the wrapper"}, "location": _location("src/a.c", line=20)},
            _thread_step("src/a.c", 40, "dereferenced"),
        ],
    )
    results = _write_import(tmp_path, _sarif(_run("CodeQL", finding)))
    issue = results[0].issues[0]
    assert issue.file == "src/a.c"
    assert issue.line == 40
    assert [(step.file, step.line, step.message) for step in issue.codeFlow] == [
        ("src/a.c", 10, "value is null"),
        ("src/a.c", 20, "from the wrapper"),
        ("src/a.c", 40, "dereferenced"),
    ]
    assert all(step.omitted is None for step in issue.codeFlow)


def test_code_flow_drops_a_step_outside_the_repo(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    finding = _with_flow(
        _finding(rule_id="null-deref", level="warning", message="null", uri="src/a.c", line=4),
        [
            _thread_step("src/a.c", 2, "start"),
            _thread_step("/etc/passwd", 1, "left the tree"),
            _thread_step("../secret.c", 3, "parent escape"),
            _thread_step("src/a.c", 4, "end"),
        ],
    )
    issue = _write_import(tmp_path, _sarif(_run("Clang", finding)))[0].issues[0]
    assert [(step.file, step.line) for step in issue.codeFlow] == [("src/a.c", 2), ("src/a.c", 4)]


def test_code_flow_reads_the_first_flow_and_thread_only(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    (tmp_path / "src" / "b.c").write_text("int y;\n", encoding="utf-8")
    finding = _finding(rule_id="div-zero", level="warning", message="zero", uri="src/a.c", line=8)
    finding["codeFlows"] = [
        {
            "threadFlows": [
                {"locations": [_thread_step("src/a.c", 3, "kept")]},
                {"locations": [_thread_step("src/b.c", 9, "other thread")]},
            ]
        },
        {"threadFlows": [{"locations": [_thread_step("src/b.c", 1, "other flow")]}]},
    ]
    issue = _write_import(tmp_path, _sarif(_run("CodeQL", finding)))[0].issues[0]
    assert [(step.file, step.line, step.message) for step in issue.codeFlow] == [
        ("src/a.c", 3, "kept")
    ]


def test_code_flow_caps_at_twelve_and_keeps_the_ends(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    steps = [_thread_step("src/a.c", index, f"step {index}") for index in range(1, 21)]
    finding = _with_flow(
        _finding(rule_id="leak", level="warning", message="leak", uri="src/a.c", line=20),
        steps,
    )
    flow = _write_import(tmp_path, _sarif(_run("Cppcheck", finding)))[0].issues[0].codeFlow
    assert len(flow) == MAX_CODE_FLOW_STEPS == 12
    assert (flow[0].file, flow[0].line, flow[0].message) == ("src/a.c", 1, "step 1")
    assert (flow[-1].file, flow[-1].line, flow[-1].message) == ("src/a.c", 20, "step 20")
    assert flow[-2].omitted == 9
    assert flow[-2].message == "9 steps omitted"
    assert flow[-2].file == ""
    assert flow[-2].line == 0


def test_code_flow_of_twelve_has_no_omission_note(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    steps = [_thread_step("src/a.c", index, f"step {index}") for index in range(1, 13)]
    finding = _with_flow(
        _finding(rule_id="leak", level="note", message="leak", uri="src/a.c", line=12),
        steps,
    )
    flow = _write_import(tmp_path, _sarif(_run("Cppcheck", finding)))[0].issues[0].codeFlow
    assert len(flow) == 12
    assert all(step.omitted is None for step in flow)
    assert flow[-1].line == 12


def test_code_flow_of_thirteen_notes_the_two_middle_steps(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    steps = [_thread_step("src/a.c", index) for index in range(1, 14)]
    finding = _with_flow(
        _finding(rule_id="leak", level="note", message="leak", uri="src/a.c", line=13),
        steps,
    )
    flow = _write_import(tmp_path, _sarif(_run("Cppcheck", finding)))[0].issues[0].codeFlow
    assert len(flow) == 12
    assert flow[0].line == 1
    assert flow[-1].line == 13
    assert flow[-2].omitted == 2
    assert flow[-2].message == "2 steps omitted"


def test_code_flow_step_message_stays_one_line(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    finding = _with_flow(
        _finding(rule_id="note", level="note", message="n", uri="src/a.c"),
        [_thread_step("src/a.c", 1, "first line\nsecond\tline")],
    )
    issue = _write_import(tmp_path, _sarif(_run("Semgrep", finding)))[0].issues[0]
    message = issue.codeFlow[0].message
    assert message == "first line second line"
    assert "\n" not in message


def test_code_flow_clips_a_long_step_message(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    finding = _with_flow(
        _finding(rule_id="note", level="note", message="n", uri="src/a.c"),
        [_thread_step("src/a.c", 1, "m" * 250)],
    )
    issue = _write_import(tmp_path, _sarif(_run("Semgrep", finding)))[0].issues[0]
    message = issue.codeFlow[0].message
    assert len(message) == 200
    assert message == "m" * 200


def test_missing_or_malformed_code_flow_leaves_the_issue(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int x;\n", encoding="utf-8")
    plain = _finding(rule_id="r", level="note", message="plain", uri="src/a.c")
    broken = _finding(rule_id="b", level="note", message="broken", uri="src/a.c")
    broken["codeFlows"] = "not-a-list"
    results = _write_import(tmp_path, _sarif(_run("Semgrep", plain, broken)))
    assert len(results[0].issues) == 2
    assert results[0].issues[0].codeFlow == []
    assert results[0].issues[1].codeFlow == []


def test_issue_json_without_code_flow_loads() -> None:
    issue = Issue.model_validate(
        {
            "severity": "LOW",
            "priority": "P3",
            "category": "demo",
            "file": "a.py",
            "line": 1,
            "title": "t",
            "explanation": "e",
            "recommendedFix": "f",
        }
    )
    assert issue.codeFlow == []


def test_path_is_numbered_in_markdown_and_a_trace_in_html() -> None:
    from repolens.report import render_markdown
    from repolens.report_html import render_full_report_html

    traced = Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="sarif.CodeQL",
        file="src/a.c",
        line=40,
        title="CodeQL: null-deref",
        explanation="Pointer may be null.",
        impact="Imported CodeQL finding (null-deref); confirm exploitability in this codebase.",
        recommendedFix="Remediate per CodeQL rule `null-deref`, then re-scan.",
        codeExample="# Address CodeQL / null-deref\n",
        source="scanner",
        codeFlow=[
            CodeFlowStep(file="src/a.c", line=10, message="value is null"),
            CodeFlowStep(message="2 steps omitted", omitted=2),
            CodeFlowStep(file="src/a.c", line=40, message="dereferenced"),
        ],
    )
    quiet = Issue(
        severity=Severity.LOW,
        priority="P3",
        category="demo",
        file="src/b.c",
        line=1,
        title="No path",
        explanation="Nothing to trace.",
        recommendedFix="Leave it.",
        source="heuristic",
    )
    report = FindingReport(
        confidence=80,
        summary=Summary(high=1, low=1, confirmed=2),
        issues=[traced, quiet],
    )
    markdown = render_markdown(report, mode="review", commit_go="n/a", push_go="n/a")
    assert "1. `src/a.c:10` — value is null" in markdown
    assert "2. 2 steps omitted" in markdown
    assert "3. `src/a.c:40` — dereferenced" in markdown
    assert markdown.count("- **Path:**") == 1
    page = render_full_report_html(report, markdown=markdown)
    assert page.count('class="trace"') == 1
    assert 'class="omit"' in page
    assert "2 steps omitted" in page
    assert "<code>src/a.c:10</code>" in page
    assert report.schemaVersion == "1.0"
    restored = Issue.model_validate_json(traced.model_dump_json())
    assert restored.codeFlow[-2].omitted == 2
    assert restored.codeFlow[0].file == "src/a.c"
