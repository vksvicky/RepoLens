"""Priority / band coercion for post-merge findings.

MVP rules (Phase 5.1):
1. ``sec.*`` categories are P1. ``rel.*`` categories are P2.
2. ``heuristic.*`` categories are capped at P2 (P1 → P2).
3. Other P1 findings are demoted to P2 unless the category is clearly
   security-related: starts with ``sec.`` or ``security``, or is / contains
   a scanner tool name (``gitleaks``, ``semgrep``, ``osv``).

True ``sec.practice_review`` P1 stays. Band coercion changes priority only;
severity and the finding itself are preserved.
"""

from __future__ import annotations

from repolens.schema import Issue

_SCANNER_MARKERS = ("gitleaks", "semgrep", "osv", "trivy", "checkov")


def _is_security_category(category: str) -> bool:
    cat = category.strip().lower()
    if cat.startswith(("sec.", "security")):
        return True
    if cat in _SCANNER_MARKERS:
        return True
    return any(marker in cat for marker in _SCANNER_MARKERS)


def coerce_issue_bands(issues: list[Issue]) -> list[Issue]:
    """Return issues with priority aligned to the category.

    A ``sec.*`` finding is P1. A ``rel.*`` finding is P2. A ``heuristic.*``
    finding is at most P2. Any other P1 that is not a security category is P2.
    Severity is unchanged.
    """
    out: list[Issue] = []
    for issue in issues:
        priority = issue.priority
        category = issue.category
        lowered = category.strip().lower()
        if lowered.startswith("sec.") and priority != "P1":
            out.append(issue.model_copy(update={"priority": "P1"}))
            continue
        if lowered.startswith("rel.") and priority != "P2":
            out.append(issue.model_copy(update={"priority": "P2"}))
            continue
        if category.startswith("heuristic.") and priority == "P1":
            out.append(issue.model_copy(update={"priority": "P2"}))
            continue
        if priority == "P1" and not _is_security_category(category):
            out.append(issue.model_copy(update={"priority": "P2"}))
            continue
        out.append(issue)
    return out
