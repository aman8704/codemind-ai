"""Chat history, review reports and generated documents."""

import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, str_enum


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class DocumentKind(StrEnum):
    README = "readme"
    API = "api"
    CODE = "code"
    ARCHITECTURE = "architecture"
    ONBOARDING = "onboarding"


class ChatSession(IdMixin, TimestampMixin, Base):
    __tablename__ = "chat_sessions"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200), default="New chat")

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ChatMessage.created_at",
    )


class ChatMessage(IdMixin, TimestampMixin, Base):
    __tablename__ = "chat_messages"

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[MessageRole] = mapped_column(str_enum(MessageRole))
    content: Mapped[str] = mapped_column(Text)
    # Source references: [{path, start_line, end_line, symbol}]
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    session: Mapped[ChatSession] = relationship(back_populates="messages")


class CodeReviewReport(IdMixin, TimestampMixin, Base):
    __tablename__ = "code_review_reports"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    file_paths: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Each finding records its origin (static tool or LLM) so the two are never mixed up.
    findings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)


class GeneratedDocument(IdMixin, TimestampMixin, Base):
    __tablename__ = "generated_documents"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[DocumentKind] = mapped_column(str_enum(DocumentKind))
    title: Mapped[str] = mapped_column(String(300))
    content: Mapped[str] = mapped_column(Text)
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    ai_generated: Mapped[bool] = mapped_column(default=False, server_default="0")


class GeneratedTest(IdMixin, TimestampMixin, Base):
    __tablename__ = "generated_tests"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    file_path: Mapped[str] = mapped_column(String(1024))
    symbol: Mapped[str] = mapped_column(String(300))
    code: Mapped[str] = mapped_column(Text)
    # Running requires the caller to send this back: proof of which code was reviewed.
    code_sha256: Mapped[str] = mapped_column(String(64))
    run_status: Mapped[str | None] = mapped_column(String(32))
    run_output: Mapped[str | None] = mapped_column(Text)
