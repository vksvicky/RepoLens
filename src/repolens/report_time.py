"""UTC stamps and the two-lane headline.

``repolens.report`` re-exports these names.
"""

from __future__ import annotations

from datetime import UTC, datetime

from repolens.report_brief import review_brief
from repolens.schema import FindingReport


def report_timestamp(when: datetime | None = None) -> datetime:
    """UTC clock used for report filenames and headings (all formats share this)."""
    if when is None:
        return datetime.now(UTC)
    if when.tzinfo is None:
        return when.replace(tzinfo=UTC)
    return when.astimezone(UTC)


def report_stamp(when: datetime | None = None) -> str:
    """Filesystem-safe UTC stamp: ``YYYY-MM-DD_HHMM`` (avoids same-day overwrites)."""
    return report_timestamp(when).strftime("%Y-%m-%d_%H%M")


def report_heading_time(when: datetime | None = None) -> str:
    """Human-readable UTC time for the report title: ``YYYY-MM-DD HH:MM UTC``."""
    return report_timestamp(when).strftime("%Y-%m-%d %H:%M UTC")


def format_duration(seconds: float | None) -> str | None:
    """Human-readable wall-clock duration for report headers."""
    if seconds is None:
        return None
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s ({total}s)"
    if minutes:
        return f"{minutes}m {secs}s ({total}s)"
    return f"{secs}s"


def format_two_lane_headline(report: FindingReport) -> str:
    """Punchy SecureVibes-style opener — provenance-honest."""
    prov = report.provenance
    fb = prov.fastBrainFiles if prov else None
    llm = prov.llmPackFiles if prov else None
    dur = format_duration(report.durationSeconds)
    parts: list[str] = []
    if fb is not None:
        fb_bit = f"Fast Brain: {fb} file(s)"
        if prov and prov.fastBrainSeconds is not None:
            fb_bit += f" in {prov.fastBrainSeconds:.1f}s"
        parts.append(fb_bit)
    if llm is not None:
        if prov and prov.llmBypassed:
            parts.append("Slow Brain: bypassed (triage clean)")
        else:
            sb_bit = f"Slow Brain: {llm} file(s)"
            if prov and prov.llmSeconds is not None:
                sb_bit += f" in {prov.llmSeconds:.1f}s"
            parts.append(sb_bit)
    if dur:
        parts.append(dur)
    parts.append(f"Release gate {review_brief(report).release_gate.lower()}")
    return " · ".join(parts)


