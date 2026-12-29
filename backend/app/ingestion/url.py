"""Strict GitHub repository URL validation (first line of SSRF defence)."""

import re
from dataclasses import dataclass

from app.core.errors import AppError

_URL = re.compile(
    r"https://github\.com/(?P<owner>[A-Za-z0-9][A-Za-z0-9-]{0,38})/"
    r"(?P<name>[A-Za-z0-9._-]{1,100}?)(?:\.git)?/?"
)


class InvalidRepositoryURLError(AppError):
    status_code = 422
    code = "invalid_repository_url"


@dataclass(frozen=True)
class RepoRef:
    owner: str
    name: str

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"


def parse_repository_url(value: str) -> RepoRef:
    match = _URL.fullmatch(value.strip())
    if not match or match["name"] in {".", ".."}:
        raise InvalidRepositoryURLError("Expected a URL like https://github.com/owner/repository")
    # GitHub names are case-insensitive: normalise to avoid duplicates.
    return RepoRef(match["owner"].lower(), match["name"].lower())
