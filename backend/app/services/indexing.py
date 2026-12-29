"""Background ingestion and indexing of one repository."""

import hashlib
import logging
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import AppError
from app.db.base import utcnow
from app.db.models import IndexingJob, JobStatus, Repository, RepositoryFile, RepositoryStatus
from app.embeddings.embedder import Embedder
from app.ingestion.archive import SourceFile, read_archive
from app.ingestion.github import GitHubClient
from app.ingestion.url import RepoRef
from app.parsing.chunker import CHUNKER_VERSION, Chunk, chunk_file
from app.vectorstore.chroma import VectorStore

logger = logging.getLogger(__name__)


def embedding_text(chunk: Chunk) -> str:
    """Path and symbol are part of what gets embedded, so they are searchable."""
    return f"{chunk.path} {chunk.symbol}\n{chunk.content}"


class Indexer:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        github: GitHubClient,
        embedder: Embedder,
        vectors: VectorStore,
        inline: bool = False,
    ) -> None:
        self.settings = settings
        self.sessions = session_factory
        self.github = github
        self.embedder = embedder
        self.vectors = vectors
        self.inline = inline
        # One worker: embedding is CPU heavy and SQLite allows a single writer.
        self._pool = None if inline else ThreadPoolExecutor(max_workers=1)

    def submit(self, job_id: uuid.UUID) -> None:
        if self._pool is None:
            self.run(job_id)
        else:
            self._pool.submit(self.run, job_id)

    def shutdown(self) -> None:
        if self._pool:
            self._pool.shutdown(wait=False, cancel_futures=True)

    def recover_interrupted(self) -> None:
        """Jobs cannot survive a restart: mark them failed so they can be retried."""
        active = [JobStatus.QUEUED, JobStatus.RUNNING]
        with self.sessions() as session:
            jobs = session.scalars(select(IndexingJob).where(IndexingJob.status.in_(active))).all()
            for job in jobs:
                job.status = JobStatus.FAILED
                job.errors = [{"path": "", "error": "Interrupted by a server restart"}]
                job.finished_at = utcnow()
                job.repository.status = RepositoryStatus.FAILED
                job.repository.error_message = "Indexing was interrupted. Analyze again."
            session.commit()

    def run(self, job_id: uuid.UUID) -> None:
        with self.sessions() as session:
            job = session.get(IndexingJob, job_id)
            if job is None:
                return
            repository = job.repository
            try:
                job.status, job.started_at = JobStatus.RUNNING, utcnow()
                repository.status, repository.error_message = RepositoryStatus.INGESTING, None
                session.commit()
                self._ingest(session, repository)
                repository.status = RepositoryStatus.INDEXING
                session.commit()
                self._index(session, repository, job)
                job.status, repository.status = JobStatus.COMPLETED, RepositoryStatus.READY
            except Exception as error:  # a background job must always record its outcome
                logger.exception("Indexing failed for job %s", job_id)
                session.rollback()
                message = error.message if isinstance(error, AppError) else "Internal error"
                job.status, repository.status = JobStatus.FAILED, RepositoryStatus.FAILED
                job.errors = [*job.errors, {"path": "", "error": message}]
                repository.error_message = message
            job.finished_at = utcnow()
            session.commit()

    def _ingest(self, session: Session, repository: Repository) -> None:
        ref = RepoRef(repository.owner, repository.name)
        info = self.github.get_info(ref)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "repo.tar.gz"
            self.github.download_tarball(
                ref, info.commit_sha, archive, self.settings.max_archive_bytes
            )
            result = read_archive(archive, self.settings)

        repository.description = info.description
        repository.default_branch = info.default_branch
        repository.commit_sha = info.commit_sha
        repository.languages = info.languages
        repository.skipped = dict(result.skipped)
        repository.file_count = len(result.files)
        self._sync_files(session, repository, result.files)
        session.commit()

    def _sync_files(
        self, session: Session, repository: Repository, sources: list[SourceFile]
    ) -> None:
        query = select(RepositoryFile).where(RepositoryFile.repository_id == repository.id)
        existing = {f.path: f for f in session.scalars(query)}
        for source in sources:
            record = existing.pop(source.path, None)
            if record is None:
                record = RepositoryFile(repository_id=repository.id, path=source.path)
                session.add(record)
            record.language = source.language
            record.size_bytes = source.size_bytes
            record.content = source.content
            record.content_hash = source.content_hash
        for removed in existing.values():
            self.vectors.delete_file(repository.id, removed.path)
            session.delete(removed)

    def _index_key(self, content_hash: str) -> str:
        key = f"{content_hash}:{self.embedder.model_name}:{CHUNKER_VERSION}"
        return hashlib.sha256(key.encode()).hexdigest()

    def _index(self, session: Session, repository: Repository, job: IndexingJob) -> None:
        query = select(RepositoryFile).where(RepositoryFile.repository_id == repository.id)
        pending = [
            f for f in session.scalars(query) if f.indexed_hash != self._index_key(f.content_hash)
        ]
        job.total_files = len(pending)
        session.commit()

        errors: list[dict[str, str]] = []
        for number, record in enumerate(pending, start=1):
            try:
                chunks = chunk_file(record.path, record.content, record.language)
                vectors = self.embedder.embed([embedding_text(c) for c in chunks]) if chunks else []
                self.vectors.replace_file(repository.id, record.path, chunks, vectors)
                record.indexed_hash = self._index_key(record.content_hash)
                record.indexed_at = utcnow()
            except Exception as error:  # one bad file must not stop the rest
                logger.exception("Could not index %s", record.path)
                errors.append({"path": record.path, "error": type(error).__name__})
            job.processed_files = number
            job.errors = list(errors)
            session.commit()

        if pending and len(errors) == len(pending):
            raise AppError("No file could be indexed. Check the embedding model configuration.")


def start_indexing(session: Session, ref: RepoRef) -> tuple[Repository, IndexingJob, bool]:
    """Creates or reuses the repository and its job. The flag says whether to submit it."""
    repository = session.scalar(
        select(Repository).where(Repository.owner == ref.owner, Repository.name == ref.name)
    )
    if repository is None:
        repository = Repository(owner=ref.owner, name=ref.name, url=ref.url)
        session.add(repository)
        session.flush()
    else:
        active = session.scalar(
            select(IndexingJob).where(
                IndexingJob.repository_id == repository.id,
                IndexingJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
            )
        )
        if active:
            return repository, active, False
    session.execute(
        update(Repository)
        .where(Repository.id == repository.id)
        .values(status=RepositoryStatus.PENDING, error_message=None)
    )
    job = IndexingJob(repository_id=repository.id)
    session.add(job)
    session.commit()
    return repository, job, True
