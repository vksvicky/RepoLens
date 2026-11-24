"""The source line names a local folder, local git, or the repository host."""

from pathlib import Path

from repolens.provenance_attest import host_label, source_label, source_value
from repolens.schema import ProvenanceBlock


def test_host_label_names_known_repository_hosts() -> None:
    assert host_label("https://github.com/acme/app.git") == "GitHub"
    assert host_label("git@bitbucket.org:acme/app.git") == "Bitbucket"
    assert host_label("ssh://git@gitlab.com/acme/app.git") == "GitLab"
    assert host_label("https://dev.azure.com/acme/project/_git/app") == "Azure DevOps"
    assert host_label("https://acme.visualstudio.com/project/_git/app") == "Azure DevOps"
    assert host_label("https://huggingface.co/acme/app") == "Hugging Face"


def test_host_label_keeps_an_unknown_hostname() -> None:
    assert host_label("https://git.example.com/acme/app.git") == "git.example.com"
    assert host_label("git@git.example.com:acme/app.git") == "git.example.com"


def test_plain_directory_is_a_local_folder(tmp_path: Path) -> None:
    assert source_label(tmp_path) == "Local folder"
    place = source_value(ProvenanceBlock(reviewedPath=str(tmp_path)))
    assert place == "Local folder"


def test_stored_label_names_bitbucket_without_probing_the_path() -> None:
    place = source_value(
        ProvenanceBlock(
            reviewedPath="/repos/sample-app",
            sourceLabel="Bitbucket",
            gitBranch="main",
            gitSha="abc123def4567890",
            dirtyTree=False,
        )
    )
    assert place == "Bitbucket · main abc123def456 (clean)"


def test_missing_path_with_a_commit_does_not_claim_a_host() -> None:
    place = source_value(
        ProvenanceBlock(
            reviewedPath="/repos/does-not-exist",
            gitSha="abc123def4567890",
        )
    )
    assert place is not None
    assert place.startswith("Local git ·")
    assert "GitHub" not in place
    assert "Bitbucket" not in place
