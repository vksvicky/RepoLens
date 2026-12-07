"""Phase 6.9: near-duplicate finding clustering."""

from __future__ import annotations

from repolens.cluster import cluster_near_duplicates
from repolens.schema import Issue, Severity


def _issue(
    *,
    severity: Severity,
    title: str,
    file: str = "a.py",
    category: str = "sec.injection",
) -> Issue:
    kwargs: dict = dict(
        severity=severity,
        priority="P1" if severity in {Severity.CRITICAL, Severity.HIGH} else "P2",
        category=category,
        file=file,
        line=1,
        title=title,
        explanation="x",
        recommendedFix="fix",
        source="llm",
    )
    if severity in {Severity.CRITICAL, Severity.HIGH}:
        kwargs["impact"] = "Attacker may exploit this."
        kwargs["codeExample"] = "return safe()"
    return Issue(**kwargs)


def test_cluster_keeps_highest_severity() -> None:
    issues = [
        _issue(severity=Severity.MEDIUM, title="Command injection in foo"),
        _issue(severity=Severity.HIGH, title="Command injection in foo"),
        _issue(severity=Severity.LOW, title="Unrelated", category="rel.bugs"),
    ]
    out = cluster_near_duplicates(issues)
    assert len(out) == 2
    high = next(i for i in out if i.category == "sec.injection")
    assert high.severity == Severity.HIGH
    assert high.clusteredCount == 2


def test_cluster_different_files_kept() -> None:
    issues = [
        _issue(severity=Severity.HIGH, title="Same title", file="a.py"),
        _issue(severity=Severity.HIGH, title="Same title", file="b.py"),
    ]
    out = cluster_near_duplicates(issues)
    assert len(out) == 2


def test_clusters_heuristic_and_llm_gitignore_twins():
    a = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.gitignore_secrets",
        file=".gitignore",
        line=1,
        title="Gitignore missing .env",
        explanation="x",
        impact="y",
        recommendedFix="z",
        codeExample="#",
        source="heuristic",
    )
    b = Issue(
        severity=Severity.HIGH,
        priority="P1",
        category="sec.repo_hygiene_secrets",
        file=".gitignore",
        line=1,
        title="Gitignore Missing .env / Secret Patterns",
        explanation="x",
        impact="y",
        recommendedFix="z",
        codeExample="#",
        source="llm",
    )
    out = cluster_near_duplicates([a, b])
    assert len(out) == 1
    assert out[0].severity == Severity.MEDIUM
    assert out[0].source == "heuristic"
    assert out[0].clusteredCount == 2


def test_cluster_tie_keeps_the_heuristic_over_an_llm_echo():
    """Same severity: a Fast Brain measurement stays. The model note does not replace it."""
    heur = Issue(
        severity=Severity.MEDIUM,
        priority="P3",
        category="heuristic.mega_file",
        file="src/big.py",
        line=1,
        title="Mega-file detected",
        explanation="File is large.",
        impact="Harder to review.",
        recommendedFix="Split it.",
        codeExample="# n/a",
        source="heuristic",
    )
    llm = Issue(
        severity=Severity.MEDIUM,
        priority="P3",
        category="arch.structure_size",
        file="src/big.py",
        line=1,
        title="Mega-file: big.py has 637 lines",
        explanation="The `_run_mode` function is 175 lines; split by command.",
        impact="Merge conflicts and review fatigue.",
        recommendedFix="Extract `_run_mode` into run_mode.py.",
        codeExample="+ from .run_mode import _run_mode",
        source="llm",
    )
    out = cluster_near_duplicates([heur, llm])
    assert len(out) == 1
    assert out[0].source == "heuristic"
    assert out[0].explanation == "File is large."
    assert out[0].clusteredCount == 2


def test_deep_nesting_measurement_survives_the_model_echo() -> None:
    """The 1624 report kept the model note and dropped the Fast Brain row."""
    measured = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.deep_nesting",
        file="src/repolens/progress.py",
        line=177,
        title="Deep nesting: progress.py has 16 deeply indented lines",
        explanation="Found 16 deeply indented lines.",
        recommendedFix="Use an early return.",
        source="heuristic",
    )
    echo = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="arch.readability_complexity",
        file="src/repolens/progress.py",
        line=177,
        title="Deep nesting: progress.py has 16 deeply indented lines",
        explanation="The model restated the nesting count.",
        recommendedFix="Split the function.",
        source="llm",
    )
    out = cluster_near_duplicates([echo, measured])
    assert len(out) == 1
    assert out[0].source == "heuristic"
    assert out[0].category == "heuristic.deep_nesting"
    assert out[0].line == 177


def test_unmapped_category_same_file_different_titles_not_collapsed() -> None:
    """Unmapped categories must not collapse solely on file + category."""
    issues = [
        _issue(
            severity=Severity.HIGH,
            title="SQL injection in query builder",
            file="db.py",
            category="sec.injection",
        ),
        _issue(
            severity=Severity.HIGH,
            title="Command injection in shell wrapper",
            file="db.py",
            category="sec.injection",
        ),
    ]
    out = cluster_near_duplicates(issues)
    assert len(out) == 2


def test_cluster_tie_prefers_scanner_over_llm() -> None:
    """Equal severity twin: scanner outranks llm."""
    scanner = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="heuristic.gitignore_secrets",
        file=".gitignore",
        line=1,
        title="Gitignore missing .env",
        explanation="scanner finding",
        impact="Secrets may leak.",
        recommendedFix="Add .env",
        codeExample="#",
        source="scanner",
    )
    llm = Issue(
        severity=Severity.MEDIUM,
        priority="P2",
        category="sec.repo_hygiene_secrets",
        file=".gitignore",
        line=1,
        title="Gitignore Missing .env / Secret Patterns",
        explanation="llm finding",
        impact="Secrets may leak.",
        recommendedFix="Add .env",
        codeExample="#",
        source="llm",
    )
    out = cluster_near_duplicates([llm, scanner])
    assert len(out) == 1
    assert out[0].source == "scanner"
    assert out[0].clusteredCount == 2


def test_local_ui_data_exposure_clusters_across_files() -> None:
    from repolens.fp_calibrations import LOCAL_UI_TAG

    one = _issue(
        severity=Severity.LOW,
        title="Token shown in a local UI text field",
        file="ios/Settings.swift",
        category="sec.data_exposure",
    )
    two = _issue(
        severity=Severity.LOW,
        title="Token shown in a local UI text field",
        file="ios/Profile.swift",
        category="sec.data_exposure",
    )
    other = _issue(
        severity=Severity.LOW,
        title="Clipboard keeps a draft",
        file="ios/Editor.swift",
        category="sec.data_exposure",
    )
    note = f"The desktop view displays the value. {LOCAL_UI_TAG}"
    tagged = [
        item.model_copy(update={"explanation": note})
        for item in (one, two, other)
    ]
    out = cluster_near_duplicates(tagged)
    assert len(out) == 2
    counts = sorted(item.clusteredCount or 1 for item in out)
    assert counts == [1, 2]
