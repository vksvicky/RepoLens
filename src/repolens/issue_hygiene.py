"""Drop model notes that repeat a measurement or deny a measurement."""

from __future__ import annotations

from pathlib import Path

from repolens.schema import Issue

_PLACEHOLDER_FILES = frozenset({"n/a", "na", "none", "unknown", "null", "-"})

_TESTING_DENIALS = (
    "lack of comprehensive testing",
    "lacks comprehensive testing",
    "lacks tests",
    "no tests",
    "without tests",
    "untested",
    "insufficient test",
)


def _repo_file(root: Path, relative: str) -> bool:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        return False
    candidate = (root / path).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return False
    return candidate.is_file()


def drop_phantom_files(issues: list[Issue], *, root: Path) -> list[Issue]:
    """Drop a model note whose path is not a file in the repository.

    A file field of ``N/A`` is not a path, so it is kept.
    """
    kept: list[Issue] = []
    for issue in issues:
        if issue.source != "llm":
            kept.append(issue)
            continue
        relative = issue.file.replace("\\", "/").removeprefix("./").strip()
        if relative.lower() in _PLACEHOLDER_FILES:
            kept.append(issue)
            continue
        if _repo_file(root, relative):
            kept.append(issue)
    return kept


def drop_llm_echoes(issues: list[Issue]) -> list[Issue]:
    """Remove a model note that repeats a confirmed finding on the same file and line.

    The confirmed finding keeps its measured severity. The note cannot raise it.
    """
    measured = {
        (issue.file.replace("\\", "/"), issue.line)
        for issue in issues
        if issue.source != "llm"
    }
    return [
        issue
        for issue in issues
        if not (
            issue.source == "llm"
            and (issue.file.replace("\\", "/"), issue.line) in measured
        )
    ]


def denies_existing_tests(issue: Issue) -> bool:
    text = f"{issue.title} {issue.explanation}".lower()
    return any(phrase in text for phrase in _TESTING_DENIALS)


_MEGA_CLAIMS = ("mega-file", "mega file", "megafile")


def claims_unmeasured_mega_file(issue: Issue) -> bool:
    text = f"{issue.title} {issue.explanation}".lower()
    return any(phrase in text for phrase in _MEGA_CLAIMS)


def drop_unmeasured_mega_claims(
    issues: list[Issue],
    *,
    mega_file_count: int | None,
) -> list[Issue]:
    """Drop a model note that calls a file a mega-file when Fast Brain counted none."""
    if mega_file_count is None or mega_file_count > 0:
        return list(issues)
    return [
        issue
        for issue in issues
        if not (issue.source == "llm" and claims_unmeasured_mega_file(issue))
    ]


def drop_testing_denials(issues: list[Issue], *, test_case_count: int) -> list[Issue]:
    """Drop a model note that says the project has no tests when Fast Brain counted some."""
    if test_case_count <= 0:
        return list(issues)
    return [
        issue
        for issue in issues
        if not (issue.source == "llm" and denies_existing_tests(issue))
    ]
