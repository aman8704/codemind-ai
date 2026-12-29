"""GitHub REST client. It only ever talks to api.github.com and codeload.github.com."""

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx2

from app.core.errors import NotFoundError, UpstreamError
from app.ingestion.url import RepoRef

API_URL = "https://api.github.com"
DOWNLOAD_HOSTS = {"codeload.github.com"}


@dataclass(frozen=True)
class RepoInfo:
    description: str | None
    default_branch: str
    commit_sha: str
    languages: dict[str, int]


class GitHubClient:
    def __init__(
        self, token: str | None = None, transport: httpx2.BaseTransport | None = None
    ) -> None:
        self._token = token
        # Redirects are followed by hand so every destination host is checked.
        self._http = httpx2.Client(
            timeout=httpx2.Timeout(30, connect=10), follow_redirects=False, transport=transport
        )

    def close(self) -> None:
        self._http.close()

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "codemind"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _check(self, response: httpx2.Response) -> None:
        if response.status_code == 404:
            raise NotFoundError("Repository not found (it may be private or empty)")
        limited = response.headers.get("x-ratelimit-remaining") == "0"
        if response.status_code == 429 or (response.status_code == 403 and limited):
            raise UpstreamError("GitHub rate limit reached. Set CODEMIND_GITHUB_TOKEN or wait.")
        if response.status_code >= 400:
            raise UpstreamError(f"GitHub returned status {response.status_code}")

    def _get(self, path: str) -> dict:
        try:
            response = self._http.get(f"{API_URL}{path}", headers=self._headers())
            # Renamed repositories redirect within the API.
            if response.status_code in (301, 302, 307):
                location = response.headers.get("location", "")
                if not location.startswith(f"{API_URL}/"):
                    raise UpstreamError("Unexpected redirect from GitHub")
                response = self._http.get(location, headers=self._headers())
            self._check(response)
            return response.json()
        except (httpx2.HTTPError, ValueError) as error:
            raise UpstreamError(f"GitHub request failed: {type(error).__name__}") from error

    def get_info(self, repo: RepoRef) -> RepoInfo:
        base = f"/repos/{repo.owner}/{repo.name}"
        data = self._get(base)
        if data.get("private"):
            raise NotFoundError("Only public repositories are supported")
        branch = data["default_branch"]
        commit = self._get(f"{base}/commits/{branch}")
        return RepoInfo(
            description=data.get("description"),
            default_branch=branch,
            commit_sha=commit["sha"],
            languages=self._get(f"{base}/languages"),
        )

    def download_tarball(self, repo: RepoRef, sha: str, destination: Path, max_bytes: int) -> None:
        url = f"{API_URL}/repos/{repo.owner}/{repo.name}/tarball/{sha}"
        try:
            response = self._http.get(url, headers=self._headers())
            if response.status_code != 302:
                self._check(response)
                raise UpstreamError("GitHub did not provide a download link")
            target = response.headers.get("location", "")
            parsed = urlparse(target)
            if parsed.scheme != "https" or parsed.hostname not in DOWNLOAD_HOSTS:
                raise UpstreamError("Refusing to download from an unexpected host")
            # No Authorization header: public archives do not need the token.
            with self._http.stream("GET", target) as stream, destination.open("wb") as out:
                self._check(stream)
                size = 0
                for block in stream.iter_bytes():
                    size += len(block)
                    if size > max_bytes:
                        raise UpstreamError("Repository archive is too large")
                    out.write(block)
        except httpx2.HTTPError as error:
            raise UpstreamError(f"Download failed: {type(error).__name__}") from error
