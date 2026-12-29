"""Importing this package registers every table on Base.metadata."""

from app.db.models.content import (
    ChatMessage,
    ChatSession,
    CodeReviewReport,
    DocumentKind,
    GeneratedDocument,
    GeneratedTest,
    MessageRole,
)
from app.db.models.repository import (
    IndexingJob,
    JobStatus,
    Repository,
    RepositoryFile,
    RepositoryStatus,
)
from app.db.models.user import User

__all__ = [
    "ChatMessage",
    "ChatSession",
    "CodeReviewReport",
    "DocumentKind",
    "GeneratedDocument",
    "GeneratedTest",
    "IndexingJob",
    "JobStatus",
    "MessageRole",
    "Repository",
    "RepositoryFile",
    "RepositoryStatus",
    "User",
]
