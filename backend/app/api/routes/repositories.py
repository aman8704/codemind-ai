from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.analysis.architecture import analyze_architecture
from app.api.deps import RepositoryDep, ServicesDep, get_file, load_sources
from app.core.errors import ConflictError
from app.core.security import rate_limit
from app.db.models import IndexingJob, Repository, RepositoryFile, RepositoryStatus
from app.db.session import SessionDep
from app.ingestion.url import parse_repository_url
from app.parsing.parser import extract_symbols
from app.schemas.repository import (
    AnalyzeRequest,
    AnalyzeResponse,
    FileContentOut,
    FileOut,
    RepositoryOut,
    StatusOut,
    SymbolOut,
)
from app.services.indexing import start_indexing

router = APIRouter(prefix="/repositories", tags=["repositories"])
BUSY = {RepositoryStatus.PENDING, RepositoryStatus.INGESTING, RepositoryStatus.INDEXING}


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    status_code=202,
    dependencies=[Depends(rate_limit)],
)
def analyze(body: AnalyzeRequest, session: SessionDep, services: ServicesDep):
    repository, job, is_new = start_indexing(session, parse_repository_url(body.url))
    if is_new:
        services.indexer.submit(job.id)
        session.refresh(repository)
        session.refresh(job)
    return {"repository": repository, "job": job}


@router.get("", response_model=list[RepositoryOut])
def list_repositories(session: SessionDep):
    return session.scalars(select(Repository).order_by(Repository.updated_at.desc())).all()


@router.get("/{repository_id}", response_model=RepositoryOut)
def get_one(repository: RepositoryDep):
    return repository


@router.delete("/{repository_id}", status_code=204)
def delete(repository: RepositoryDep, session: SessionDep, services: ServicesDep) -> None:
    if repository.status in BUSY:
        raise ConflictError("Wait for indexing to finish before deleting")
    services.vectors.delete_repository(repository.id)
    session.delete(repository)
    session.commit()


@router.get("/{repository_id}/status", response_model=StatusOut)
def status(repository: RepositoryDep, session: SessionDep):
    job = session.scalar(
        select(IndexingJob)
        .where(IndexingJob.repository_id == repository.id)
        .order_by(IndexingJob.created_at.desc())
        .limit(1)
    )
    return {"status": repository.status, "error_message": repository.error_message, "job": job}


@router.get("/{repository_id}/files", response_model=list[FileOut])
def files(repository: RepositoryDep, session: SessionDep):
    return session.scalars(
        select(RepositoryFile)
        .where(RepositoryFile.repository_id == repository.id)
        .order_by(RepositoryFile.path)
    ).all()


@router.get("/{repository_id}/files/content", response_model=FileContentOut)
def file_content(
    repository: RepositoryDep, session: SessionDep, path: str = Query(max_length=1024)
):
    return get_file(session, repository, path)


@router.get("/{repository_id}/symbols", response_model=list[SymbolOut])
def symbols(repository: RepositoryDep, session: SessionDep, path: str = Query(max_length=1024)):
    record = get_file(session, repository, path)
    return [
        {
            "name": s.qualified_name,
            "kind": s.kind,
            "start_line": s.start_line,
            "end_line": s.end_line,
        }
        for s in extract_symbols(record.content, record.language)
    ]


@router.get("/{repository_id}/architecture", dependencies=[Depends(rate_limit)])
def architecture(repository: RepositoryDep, session: SessionDep) -> dict:
    return analyze_architecture(load_sources(session, repository))
