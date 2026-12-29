"""Reads a repository tarball in memory. Nothing is ever extracted to disk or executed."""

import hashlib
import tarfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import Settings
from app.core.errors import AppError
from app.ingestion import filters
from app.parsing.languages import detect_language

MAX_UNPACKED_BYTES = 500_000_000


@dataclass(frozen=True)
class SourceFile:
    path: str
    language: str | None
    size_bytes: int
    content: str
    content_hash: str


@dataclass
class ArchiveResult:
    files: list[SourceFile] = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)


def read_archive(archive: Path, settings: Settings) -> ArchiveResult:
    result = ArchiveResult()
    unpacked = total = 0
    try:
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar:
                unpacked += member.size
                if unpacked > MAX_UNPACKED_BYTES:
                    raise AppError("Repository is too large to process")
                if not member.isfile():  # directories, symlinks and devices
                    continue
                # GitHub wraps everything in one "owner-repo-sha/" folder.
                path = member.name.partition("/")[2]
                if reason := filters.path_skip_reason(path):
                    result.skipped[reason] += 1
                    continue
                if member.size > settings.max_file_bytes:
                    result.skipped["too_large"] += 1
                    continue
                if len(result.files) >= settings.max_files or total >= settings.max_total_bytes:
                    result.skipped["repository_limit"] += 1
                    continue
                data = tar.extractfile(member).read()
                text = filters.decode_text(data)
                if text is None:
                    result.skipped["binary"] += 1
                    continue
                if filters.is_generated(text):
                    result.skipped["generated"] += 1
                    continue
                text = filters.redact_secrets(text.replace("\r\n", "\n"))
                total += len(data)
                result.files.append(
                    SourceFile(
                        path=path,
                        language=detect_language(path),
                        size_bytes=len(data),
                        content=text,
                        content_hash=hashlib.sha256(text.encode()).hexdigest(),
                    )
                )
    except tarfile.TarError as error:
        raise AppError("Could not read the repository archive") from error
    return result
