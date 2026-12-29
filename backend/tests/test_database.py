from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    ChatMessage,
    ChatSession,
    MessageRole,
    Repository,
    RepositoryFile,
    RepositoryStatus,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


def make_repository() -> Repository:
    return Repository(owner="octocat", name="hello", url="https://github.com/octocat/hello")


def test_repository_defaults(session: Session) -> None:
    repository = make_repository()
    session.add(repository)
    session.commit()

    assert repository.id is not None
    assert repository.status is RepositoryStatus.PENDING
    assert repository.languages == {}


def test_duplicate_repository_is_rejected(session: Session) -> None:
    session.add_all([make_repository(), make_repository()])

    with pytest.raises(IntegrityError):
        session.commit()


def test_deleting_repository_cascades_in_database(session: Session) -> None:
    repository = make_repository()
    repository.files.append(RepositoryFile(path="a.py", size_bytes=1, content_hash="h"))
    session.add(repository)
    session.flush()
    chat = ChatSession(repository_id=repository.id)
    chat.messages.append(ChatMessage(role=MessageRole.USER, content="hi"))
    session.add(chat)
    session.commit()

    session.delete(repository)
    session.commit()

    for model in (RepositoryFile, ChatSession, ChatMessage):
        assert session.scalar(select(func.count()).select_from(model)) == 0


def test_migrations_match_models(tmp_path: Path) -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{tmp_path / 'test.db'}")

    command.upgrade(config, "head")
    command.check(config)  # raises if the models have changes with no migration
    command.downgrade(config, "base")
