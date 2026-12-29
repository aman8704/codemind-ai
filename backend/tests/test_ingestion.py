from pathlib import Path

import httpx2
import pytest

from app.core.config import Settings
from app.core.errors import NotFoundError, UpstreamError
from app.ingestion.archive import read_archive
from app.ingestion.filters import redact_secrets
from app.ingestion.github import GitHubClient
from app.ingestion.url import InvalidRepositoryURLError, RepoRef, parse_repository_url
from tests.conftest import SAMPLE_REPO, make_tarball


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/Octo/Shop",
        "https://github.com/octo/shop.git",
        " https://github.com/octo/shop/ ",
    ],
)
def test_valid_urls(url: str) -> None:
    assert parse_repository_url(url) == RepoRef("octo", "shop")


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b",
        "https://github.com.evil.com/a/b",
        "https://evil.com/github.com/a/b",
        "https://user@github.com/a/b",
        "https://github.com:8080/a/b",
        "https://github.com/a/..",
        "https://github.com/a/b/tree/main",
        "file:///etc/passwd",
        "https://169.254.169.254/latest",
    ],
)
def test_invalid_urls(url: str) -> None:
    with pytest.raises(InvalidRepositoryURLError):
        parse_repository_url(url)


def test_archive_filters_files(tmp_path: Path, settings: Settings) -> None:
    make_tarball(tmp_path / "r.tar.gz", SAMPLE_REPO | {"big.txt": "x" * 300_000, "../evil": "x"})

    result = read_archive(tmp_path / "r.tar.gz", settings)

    paths = {f.path for f in result.files}
    assert paths == {"README.md", "app/__init__.py", "app/auth.py", "app/main.py", "app/models.py"}
    assert result.skipped == {
        "ignored_directory": 1, "sensitive": 1, "binary": 1, "too_large": 1, "unsafe_path": 1,
    }  # fmt: skip


def test_secrets_are_redacted_without_moving_lines() -> None:
    key = "-----BEGIN RSA PRIVATE KEY-----\nabc\n-----END RSA PRIVATE KEY-----"
    text = f"a = 'AKIAABCDEFGHIJKLMNOP'\n{key}\nb = 1"

    redacted = redact_secrets(text)

    assert "AKIA" not in redacted and "abc" not in redacted
    assert redacted.split("\n")[-1] == "b = 1"
    assert len(redacted.split("\n")) == len(text.split("\n"))


def client_for(handler) -> GitHubClient:
    return GitHubClient("tok", transport=httpx2.MockTransport(handler))


def test_download_refuses_foreign_redirect(tmp_path: Path) -> None:
    github = client_for(
        lambda request: httpx2.Response(302, headers={"location": "https://evil.example/x"})
    )
    with pytest.raises(UpstreamError, match="unexpected host"):
        github.download_tarball(RepoRef("a", "b"), "sha", tmp_path / "x", 100)


def test_download_sends_no_token_to_download_host_and_caps_size(tmp_path: Path) -> None:
    seen = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "api.github.com":
            return httpx2.Response(302, headers={"location": "https://codeload.github.com/a"})
        seen["auth"] = request.headers.get("authorization")
        return httpx2.Response(200, content=b"x" * 200)

    with pytest.raises(UpstreamError, match="too large"):
        client_for(handler).download_tarball(RepoRef("a", "b"), "sha", tmp_path / "x", 100)
    assert seen["auth"] is None


@pytest.mark.parametrize(
    ("response", "error", "message"),
    [
        (httpx2.Response(404), NotFoundError, "not found"),
        (httpx2.Response(403, headers={"x-ratelimit-remaining": "0"}), UpstreamError, "rate limit"),
        (httpx2.Response(500), UpstreamError, "status 500"),
    ],
)
def test_github_errors(response, error, message) -> None:
    with pytest.raises(error, match=message):
        client_for(lambda request: response).get_info(RepoRef("a", "b"))


def test_github_timeout_is_reported() -> None:
    def handler(request):
        raise httpx2.ConnectTimeout("slow", request=request)

    with pytest.raises(UpstreamError, match="ConnectTimeout"):
        client_for(handler).get_info(RepoRef("a", "b"))
