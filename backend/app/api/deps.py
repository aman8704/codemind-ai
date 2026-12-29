import uuid
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select

from app.core.errors import ConflictError, NotFoundError
from app.db.models import Repository, RepositoryFile, RepositoryStatus
from app.db.session import SessionDep
from app.services.container import Services


def get_services(request: Request) -> Services:
    return request.app.state.services


ServicesDep = Annotated[Services, Depends(get_services)]


def get_repository(repository_id: uuid.UUID, session: SessionDep) -> Repository:
    repository = session.get(Repository, repository_id)
    if repository is None:
        raise NotFoundError("Repository not found")
    return repository


RepositoryDep = Annotated[Repository, Depends(get_repository)]


def get_ready_repository(repository: RepositoryDep) -> Repository:
    if repository.status != RepositoryStatus.READY:
        raise ConflictError("The repository is not indexed yet")
    return repository


ReadyRepositoryDep = Annotated[Repository, Depends(get_ready_repository)]


def get_file(session: SessionDep, repository: Repository, path: str) -> RepositoryFile:
    """Files are looked up in the database by repository: no filesystem path is ever used."""
    record = session.scalar(
        select(RepositoryFile).where(
            RepositoryFile.repository_id == repository.id, RepositoryFile.path == path
        )
    )
    if record is None:
        raise NotFoundError("File not found in this repository")
    return record


def load_sources(session: SessionDep, repository: Repository) -> list[tuple[str, str | None, str]]:
    rows = session.execute(
        select(RepositoryFile.path, RepositoryFile.language, RepositoryFile.content)
        .where(RepositoryFile.repository_id == repository.id)
        .order_by(RepositoryFile.path)
    )
    return [tuple(row) for row in rows]
