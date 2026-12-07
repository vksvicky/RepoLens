"""Lists already recorded on a review. A missing list is named, not invented."""

from __future__ import annotations

from repolens.schema import FindingReport, Issue

ABSENT_LIST = "This review did not record this list.\n"
LIST_MEMBERS = ("secrets.txt", "cves.txt", "iac.txt", "cycles.txt")


def _is_secret(issue: Issue) -> bool:
    return issue.category in {"gitleaks", "heuristic.gitignore_secrets"}


def _is_cve(issue: Issue) -> bool:
    if issue.category == "osv":
        return True
    return issue.category == "trivy" and bool(issue.advisoryId)


def _is_iac(issue: Issue) -> bool:
    if issue.category == "checkov":
        return True
    return issue.category == "trivy" and not issue.advisoryId


def _format_issues(issues: list[Issue]) -> str:
    if not issues:
        return ABSENT_LIST
    return "".join(f"{issue.file}:{issue.line} {issue.title}\n" for issue in issues)


def _cycles_text(report: FindingReport) -> str:
    rows = [issue for issue in report.issues if issue.category == "arch.import_cycle"]
    if rows:
        return _format_issues(rows)
    if report.graph is not None:
        return f"This review recorded {report.graph.cycleCount} import cycles.\n"
    return ABSENT_LIST


def due_diligence_members(report: FindingReport) -> dict[str, bytes]:
    """Four list files. Licenses and invented advisory ids are not added."""
    secrets = _format_issues([issue for issue in report.issues if _is_secret(issue)])
    cves = _format_issues([issue for issue in report.issues if _is_cve(issue)])
    iac = _format_issues([issue for issue in report.issues if _is_iac(issue)])
    payloads = (secrets, cves, iac, _cycles_text(report))
    return {
        name: text.encode("utf-8")
        for name, text in zip(LIST_MEMBERS, payloads, strict=True)
    }
