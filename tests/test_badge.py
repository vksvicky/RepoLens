"""The offline badge is the packaged pill, not the stacked-plate logo."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from repolens.cli import app

runner = CliRunner()


def test_badge_writes_the_packaged_pill(tmp_path: Path) -> None:
    dest = tmp_path / "out" / "badge.svg"
    result = runner.invoke(app, ["badge", "--out", str(dest)])
    assert result.exit_code == 0, result.stdout
    text = dest.read_text(encoding="utf-8")
    packaged = (
        Path(__file__).resolve().parents[1] / "src" / "repolens" / "repolens-badge.svg"
    ).read_text(encoding="utf-8")
    assert text == packaged
    lowered = text.lower()
    assert "<script" not in lowered
    assert 'href="http' not in lowered
    assert "href='http" not in lowered
    assert 'width="130"' in text
    assert "audited" in text


def test_docs_name_uvx_and_the_marketplace_steps() -> None:
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    publishing = (root / "docs" / "publishing.md").read_text(encoding="utf-8")
    assert "uvx --from repolens-audit repolens" in readme
    assert "repolens badge" in readme
    assert "## GitHub Marketplace" in publishing
    assert "does not publish the listing" in publishing
    assert "action.yml" in publishing

