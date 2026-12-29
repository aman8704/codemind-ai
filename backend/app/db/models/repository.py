import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, str_enum


class RepositoryStatus(StrEnum):
    PENDING = "pending"
    INGESTING = "ingesting"
    INDEXING = "indexing"
    READY = "ready"
    FAILED = "failed"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


def _repository_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)


class Repository(IdMixin, TimestampMixin, Base):
    __tablename__ = "repositories"
    __table_args__ = (UniqueConstraint("owner", "name"),)

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    owner: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    url: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)
    default_branch: Mapped[str | None] = mapped_column(String(255))
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    languages: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    file_count: Mapped[int] = mapped_column(default=0)
    skipped: Mapped[dict[str, int]] = mapped_column(JSON, default=dict, server_default="{}")
    error_message: Mapped[str | None] = mapped_column(Text)
    status: Mapped[RepositoryStatus] = mapped_column(
        str_enum(RepositoryStatus), default=RepositoryStatus.PENDING
    )

    files: Mapped[list["RepositoryFile"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan", passive_deletes=True
    )
    indexing_jobs: Mapped[list["IndexingJob"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan", passive_deletes=True
    )


class RepositoryFile(IdMixin, TimestampMixin, Base):
    __tablename__ = "repository_files"
    __table_args__ = (UniqueConstraint("repository_id", "path"),)

    repository_id: Mapped[uuid.UUID] = _repository_fk()
    path: Mapped[str] = mapped_column(String(1024))
    language: Mapped[str | None] = mapped_column(String(50))
    size_bytes: Mapped[int]
    content_hash: Mapped[str] = mapped_column(String(64))
    # Text is kept in the database (secrets redacted); nothing is served from disk.
    content: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Compared with content_hash to skip re-indexing unchanged files.
    indexed_hash: Mapped[str | None] = mapped_column(String(64))
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    repository: Mapped[Repository] = relationship(back_populates="files")


class IndexingJob(IdMixin, TimestampMixin, Base):
    __tablename__ = "indexing_jobs"

    repository_id: Mapped[uuid.UUID] = _repository_fk()
    status: Mapped[JobStatus] = mapped_column(str_enum(JobStatus), default=JobStatus.QUEUED)
    total_files: Mapped[int] = mapped_column(default=0)
    processed_files: Mapped[int] = mapped_column(default=0)
    errors: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    repository: Mapped[Repository] = relationship(back_populates="indexing_jobs")
