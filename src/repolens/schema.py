"""Canonical finding report schema."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class Severity(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


Priority = Literal["P1", "P2", "P3"]
FixTiming = Literal["immediately", "before launch", "after launch", "if time permits"]


IssueSource = Literal["scanner", "heuristic", "llm", "graph", "architecture"]


class CodeFlowStep(BaseModel):
    """One location on an imported defect path, or a note that steps were cut."""

    file: str = ""
    line: int = Field(default=0, ge=0)
    message: str = ""
    omitted: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def location_or_note(self) -> CodeFlowStep:
        if self.omitted is not None:
            if self.file or self.line:
                raise ValueError("An omission note has no location")
            return self
        if not self.file or self.line < 1:
            raise ValueError("A path step needs a file and a line")
        return self


class ButterflyCall(BaseModel):
    """One caller or callee on an issue-scoped strip."""

    name: str
    file: str
    line: int = Field(ge=1)
    depth: int = Field(ge=1, le=2)


class ButterflyBlock(BaseModel):
    """Callers and callees of the function that contains an issue. Not a finding."""

    function: str
    callers: list[ButterflyCall] = Field(default_factory=list)
    callees: list[ButterflyCall] = Field(default_factory=list)


class Issue(BaseModel):
    severity: Severity
    priority: Priority
    category: str
    file: str
    line: int = Field(ge=1)
    title: str
    explanation: str
    impact: str = ""
    recommendedFix: str
    codeExample: str = ""
    fixTiming: FixTiming = "before launch"
    cwe: str | None = None
    owasp: str | None = None
    # Phase 6: hybrid identity for explain lookup (optional for older reports).
    stableId: str | None = None
    runId: str | None = None
    # Phase 6.3: provenance for CI gates (scanner vs heuristic vs llm).
    source: IssueSource | None = None
    # Set only for a --git-diff review. None means the tag is omitted.
    introducedInDiff: bool | None = None
    # Same fact as introducedInDiff, stored as a word the JSON reader can see.
    diffStatus: Literal["new", "baseline"] | None = None
    # Phase 6.4: Verification & Anchor for SARIF (optional).
    anchorQuote: str | None = None
    anchorContext: str | None = None
    locationVerified: bool | None = None
    # grounded | suspect | skipped — set when verify_findings runs
    verificationStatus: Literal["grounded", "suspect", "skipped"] | None = None
    # Phase 6.9: scanner-owned SCA facts + best-effort usage hint (not reachability).
    packageName: str | None = None
    installedVersion: str | None = None
    fixedVersion: str | None = None
    advisoryId: str | None = None
    usageHint: Literal["referenced_in_source", "no_reference_found"] | None = None
    usageHintDetail: str = ""
    # Imported SARIF whose location is an http(s) URL. None for a file on disk.
    runtimeUrl: str | None = None
    clusteredCount: int | None = Field(default=None, ge=1)
    # Phase 6.x / #14: multi-source provenance for collapsed SCA rows.
    evidenceSources: list[str] = Field(default_factory=list)
    # Imported SARIF path. Empty when the result has no in-repo code flow.
    codeFlow: list[CodeFlowStep] = Field(default_factory=list)
    # Callers and callees at this line. Absent for a note, P3, or an unresolved line.
    butterfly: ButterflyBlock | None = None

    @model_validator(mode="after")
    def require_impact_and_example_for_high(self) -> Issue:
        if self.severity in {Severity.CRITICAL, Severity.HIGH}:
            if not self.impact.strip():
                raise ValueError("Critical/High findings require non-empty impact")
            if not self.codeExample.strip():
                raise ValueError("Critical/High findings require non-empty codeExample")
        return self

    @model_validator(mode="after")
    def align_nonblocking_timing(self) -> Issue:
        """A Medium or Low does not fail the release, so the card cannot say launch."""
        if self.severity in {Severity.MEDIUM, Severity.LOW} and self.fixTiming in {
            "immediately",
            "before launch",
        }:
            self.fixTiming = "if time permits"
        return self


class Summary(BaseModel):
    """Severity counts are confirmed items only. Review notes are a separate count."""

    critical: int = Field(ge=0, default=0)
    high: int = Field(ge=0, default=0)
    medium: int = Field(ge=0, default=0)
    low: int = Field(ge=0, default=0)
    confirmed: int = Field(ge=0, default=0)
    reviewNotes: int = Field(ge=0, default=0)


class ArchitectureScores(BaseModel):
    architecture: int = Field(ge=1, le=10)
    security: int = Field(ge=1, le=10)
    maintainability: int = Field(ge=1, le=10)
    performance: int = Field(ge=1, le=10)
    scalability: int = Field(ge=1, le=10)
    productionReadiness: int = Field(ge=1, le=10)


class ScannerRun(BaseModel):
    tool: str
    status: Literal["ran", "skipped", "failed"]
    detail: str = ""
    findingCount: int = Field(ge=0, default=0)
    # Present only when the tool ran. A skip or failure omits the number.
    durationSeconds: float | None = Field(default=None, ge=0)


class CoverageBlock(BaseModel):
    """Optional coverage tally (deep mode); omitted in older reports."""

    covered: list[str] = Field(default_factory=list)
    na: dict[str, str] = Field(default_factory=dict)
    missed: list[str] = Field(default_factory=list)
    # One plain sentence per missed id. Same text as the Markdown coverage section.
    missedNotes: dict[str, str] = Field(default_factory=dict)
    # Fact that answered a checklist id when no finding covers it.
    coveredNotes: dict[str, str] = Field(default_factory=dict)


class SupplyChainBlock(BaseModel):
    """Phase 6.2 SBOM / license inventory (scanner-owned; optional)."""

    sbomPath: str | None = None
    sbomFormat: str | None = None  # e.g. cyclonedx
    licenses: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class QualityScorecard(BaseModel):
    """Fast Brain deterministic quality signals (optional on report)."""

    megaFileCount: int = Field(ge=0, default=0)
    deepNestingCount: int = Field(ge=0, default=0)
    nearCloneClusters: int = Field(ge=0, default=0)
    nearCloneOccurrences: int = Field(ge=0, default=0)
    nearCloneFindingsEmitted: int = Field(ge=0, default=0)
    filesScanned: int = Field(ge=0, default=0)
    notes: list[str] = Field(default_factory=list)


class ComplexityHotspot(BaseModel):
    """One function row for the Top-10 complexity table (Fast Brain)."""

    file: str
    function: str
    line: int = Field(ge=1)
    cyclomatic: int = Field(ge=0)
    cognitive: int = Field(ge=0)
    # Modules that import this file. None when the import graph did not measure it.
    importerCount: int | None = Field(default=None, ge=0)


class ComplexityBlock(BaseModel):
    """Fast Brain cyclomatic + cognitive summary (optional on report)."""

    functionsAnalysed: int = Field(ge=0, default=0)
    issueCount: int = Field(ge=0, default=0)
    # Split of issueCount. Older reports omit these; a render then infers from the max.
    mediumCount: int = Field(ge=0, default=0)
    highCount: int = Field(ge=0, default=0)
    maxCyclomatic: int = Field(ge=0, default=0)
    maxCognitive: int = Field(ge=0, default=0)
    p95Cyclomatic: int = Field(ge=0, default=0)
    p95Cognitive: int = Field(ge=0, default=0)
    # Older reports omit these. The defaults match [complexity] in the example config.
    hotspotLimit: int = Field(ge=0, le=50, default=10)
    topNAiExplanations: int = Field(ge=0, le=10, default=5)
    cyclomaticHigh: int = Field(ge=11, le=50, default=20)
    cognitiveHigh: int = Field(ge=16, le=100, default=25)
    hotspots: list[ComplexityHotspot] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class TestingInventoryBlock(BaseModel):
    """Fast Brain test presence signal (files + cases, not file-only ratio)."""

    __test__ = False  # not a pytest test class

    testFileCount: int = Field(ge=0, default=0)
    testCaseCount: int = Field(ge=0, default=0)
    productionFunctionCount: int = Field(ge=0, default=0)
    testsPerProductionFunction: float = Field(ge=0, default=0.0)
    lineCoveragePercent: float | None = Field(default=None, ge=0, le=100)
    notes: list[str] = Field(default_factory=list)


class StillImported(BaseModel):
    """A module a change stopped importing that another module still imports."""

    module: str
    importers: list[str] = Field(default_factory=list)


class GraphBlock(BaseModel):
    """G1: deterministic Python import graph summary (optional)."""

    status: str
    cyclicity: int = 0
    cycleCount: int = 0
    moduleCount: int = 0
    packageCount: int = 0
    # Modules nothing else imports. Facts, not findings.
    unreferencedModules: list[str] = Field(default_factory=list)
    # A removed import whose module is still imported by someone else.
    stillImported: list[StillImported] = Field(default_factory=list)


class PassTiming(BaseModel):
    """One Slow Brain pass. A resumed pass leaves the generation fields empty."""

    passName: str
    outcome: Literal["live", "resumed", "reused"]
    queueWaitSeconds: float | None = Field(default=None, ge=0)
    timeToFirstTokenSeconds: float | None = Field(default=None, ge=0)
    generationSeconds: float | None = Field(default=None, ge=0)
    promptChars: int | None = Field(default=None, ge=0)
    outputChars: int | None = Field(default=None, ge=0)
    charsPerSecond: float | None = Field(default=None, ge=0)
    # Set only when the transport reports a usage total. This is not a tokenizer.
    tokenCount: int | None = Field(default=None, ge=0)


class ProvenanceBlock(BaseModel):
    """Phase 6.3 report provenance for CI / audit trails."""

    repoLensVersion: str | None = None
    reviewedPath: str | None = None
    # Local folder, Local git, or a host name such as Bitbucket. Optional on older reports.
    sourceLabel: str | None = None
    gitSha: str | None = None
    gitBranch: str | None = None
    model: str | None = None
    provider: str | None = None
    scannerTools: list[str] = Field(default_factory=list)
    triageRouting: bool = False
    llmBypassed: bool = False
    triageHits: int = 0
    failOnScannerOnly: bool = False
    # Phase 6.11 Two-Lane honesty
    fastBrainFiles: int | None = None
    llmPackFiles: int | None = None
    fastBrainSeconds: float | None = Field(default=None, ge=0)
    llmSeconds: float | None = Field(default=None, ge=0)
    queueWaitSeconds: float | None = Field(default=None, ge=0)
    # Attestation (Metis E): dirty tree, digests, template + journal tip
    dirtyTree: bool | None = None
    scannerDigests: dict[str, str] = Field(default_factory=dict)
    promptTemplateHash: str | None = None
    # Pass name → instruction digest, or "rejected" when that file failed validation.
    dspyInstructionHash: dict[str, str] = Field(default_factory=dict)
    journalTipHash: str | None = None
    notes: list[str] = Field(default_factory=list)
    # Invocation recorded after preset resolution (optional on older reports).
    command: str | None = None
    expandedArgv: list[str] = Field(default_factory=list)
    # Project skip globs active for this review. Empty on older reports.
    skipPaths: list[str] = Field(default_factory=list)
    # Top file kinds in the Fast Brain inventory, most common first. Empty on older reports.
    scannedKinds: list[str] = Field(default_factory=list)
    # Secret spans masked in prompts sent to a non-local model. 0 on older reports.
    redactedSecretSpans: int = Field(default=0, ge=0)
    # Python process only. Not Ollama and not OS memory pressure.
    pythonPeakRssBytes: int | None = Field(default=None, ge=0)
    pythonRssNote: str | None = None
    passTimings: list[PassTiming] = Field(default_factory=list)


class SuppressedIssue(BaseModel):
    """Phase 6.7: finding kept for audit but excluded from gates/SARIF."""

    issue: Issue
    reason: str
    mechanism: Literal["ignore_file", "disable_comment"]
    note: str = ""


class ChangeSetBlock(BaseModel):
    """#16: Slow Brain pack restricted to a git change-set (scanners/Fast Brain stay whole-tree)."""

    base: str | None = None
    pathCount: int = 0
    gitPathCount: int | None = Field(default=None, ge=0)
    paths: list[str] = Field(default_factory=list)
    note: str = (
        "Slow Brain restricted to git change-set; scanners and Fast Brain remain whole-tree"
    )


class FindingReport(BaseModel):
    schemaVersion: str = "1.0"
    confidence: int = Field(ge=0, le=100)
    summary: Summary
    issues: list[Issue] = Field(default_factory=list)
    suppressedIssues: list[SuppressedIssue] = Field(default_factory=list)
    durabilityGaps: list[str] = Field(default_factory=list)
    scores: ArchitectureScores | None = None
    scannerRuns: list[ScannerRun] = Field(default_factory=list)
    coverage: CoverageBlock | None = None
    supplyChain: SupplyChainBlock | None = None
    graph: GraphBlock | None = None
    # Import-graph facts (outline, package rollup, communities). Not a finding.
    graphMap: dict[str, Any] | None = None
    # Candidate cycle cut for a --full review. Null otherwise. Not a finding.
    cycleCut: dict[str, Any] | None = None
    changeSet: ChangeSetBlock | None = None
    # Facts for a git change-set. Null when the review had no change-set.
    whatBreaks: dict[str, Any] | None = None
    provenance: ProvenanceBlock | None = None
    # Phase 5.1 audit metrics (optional for backward compatibility with older reports).
    securityAuditConfidence: int | None = Field(default=None, ge=0, le=100)
    architectureAuditConfidence: int | None = Field(default=None, ge=0, le=100)
    reliabilityAuditConfidence: int | None = Field(default=None, ge=0, le=100)
    # Plain sentences for a band or the gate under 70%. Same text as Markdown.
    scoreNotes: list[str] = Field(default_factory=list)
    # True when a checklist pass failed to package its answer (INCOMPLETE, not 0%).
    auditIncomplete: bool = False
    # Wall-clock seconds for the full review command (inventory → report write).
    durationSeconds: float | None = Field(default=None, ge=0)
    # True when this report came from a fresh successful LLM call (not reuse).
    llmCompleted: bool = False
    # True when adaptive --changed (or equivalent) produced an empty LLM pack.
    llmSkipped: bool = False
    # When set, AI findings were carried forward from this prior pass label.
    llmReusedFrom: str | None = None
    # Phase 6.3: triage decided the LLM should not run (scanners clean).
    llmBypassed: bool = False
    triageHits: int | None = None
    # #14: raw finding tallies before cross-source SCA collapse (unique → summary).
    rawCriticalHighCount: int | None = Field(default=None, ge=0)
    rawTotalFindings: int | None = Field(default=None, ge=0)
    # #15: count of JSON micro-repair attempts across deep / single-shot LLM calls.
    llmRepairAttempts: int | None = Field(default=None, ge=0)
    quality: QualityScorecard | None = None
    complexity: ComplexityBlock | None = None
    testing: TestingInventoryBlock | None = None

    @field_validator("confidence")
    @classmethod
    def confidence_range(cls, value: int) -> int:
        if not 0 <= value <= 100:
            raise ValueError("confidence must be 0–100")
        return value

    def recount_summary(self) -> Summary:
        counts = Summary()
        notes = 0
        for issue in self.issues:
            # Model prose does not change the four severity counts. Scanners and Fast Brain do.
            if issue.source == "llm":
                notes += 1
                continue
            if issue.severity == Severity.CRITICAL:
                counts.critical += 1
            elif issue.severity == Severity.HIGH:
                counts.high += 1
            elif issue.severity == Severity.MEDIUM:
                counts.medium += 1
            else:
                counts.low += 1
        counts.confirmed = counts.critical + counts.high + counts.medium + counts.low
        counts.reviewNotes = notes
        return counts
