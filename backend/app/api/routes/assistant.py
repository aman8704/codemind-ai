"""Chat, code review, documentation and test generation."""

import hashlib
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.analysis.architecture import analyze_architecture
from app.analysis.review import ai_review
from app.analysis.static import run_static_analysis
from app.api.deps import (
    ReadyRepositoryDep,
    RepositoryDep,
    ServicesDep,
    get_file,
    load_sources,
)
from app.core.errors import NotFoundError
from app.core.security import rate_limit
from app.db.base import utcnow
from app.db.models import (
    ChatMessage,
    ChatSession,
    CodeReviewReport,
    DocumentKind,
    GeneratedDocument,
    GeneratedTest,
    MessageRole,
)
from app.db.session import SessionDep
from app.generation.documentation import generate_document
from app.generation.tests import generate_tests
from app.parsing.chunker import chunk_file
from app.schemas.repository import (
    ChatRequest,
    ChatResponse,
    DocumentOut,
    DocumentRequest,
    GeneratedTestOut,
    GenerateTestsRequest,
    MessageOut,
    ReviewOut,
    ReviewRequest,
    RunTestsRequest,
    SessionOut,
)

router = APIRouter(prefix="/repositories/{repository_id}", tags=["assistant"])
limited = [Depends(rate_limit)]


def _chat_session(session: SessionDep, repository_id: uuid.UUID, session_id: uuid.UUID):
    chat = session.get(ChatSession, session_id)
    if chat is None or chat.repository_id != repository_id:
        raise NotFoundError("Chat session not found")
    return chat


@router.post("/chat", response_model=ChatResponse, dependencies=limited)
def chat(
    body: ChatRequest,
    repository: ReadyRepositoryDep,
    session: SessionDep,
    services: ServicesDep,
):
    conversation = (
        _chat_session(session, repository.id, body.session_id) if body.session_id else None
    )
    history = [(m.role.value, m.content) for m in conversation.messages] if conversation else []
    sources = load_sources(session, repository)
    overview = [
        chunk
        for path, language, content in sources
        if path.lower() == "readme.md"
        for chunk in chunk_file(path, content, language)[:2]
    ]
    answer = services.rag.answer(
        repository.id, body.question, history, [p for p, _, _ in sources], overview
    )

    if conversation is None:
        conversation = ChatSession(repository_id=repository.id, title=body.question[:80])
        session.add(conversation)
        session.flush()
    asked = utcnow()
    session.add(
        ChatMessage(
            session_id=conversation.id,
            role=MessageRole.USER,
            content=body.question,
            created_at=asked,
        )
    )
    session.add(
        ChatMessage(
            session_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content=answer.text,
            sources=answer.sources,
        )
    )
    session.commit()
    return {
        "session_id": conversation.id,
        "answer": answer.text,
        "sources": answer.sources,
        "warnings": answer.warnings,
    }


@router.get("/chat/sessions", response_model=list[SessionOut])
def chat_sessions(repository: RepositoryDep, session: SessionDep):
    return session.scalars(
        select(ChatSession)
        .where(ChatSession.repository_id == repository.id)
        .order_by(ChatSession.created_at.desc())
    ).all()


@router.get("/chat/sessions/{session_id}", response_model=list[MessageOut])
def chat_messages(session_id: uuid.UUID, repository: RepositoryDep, session: SessionDep):
    return _chat_session(session, repository.id, session_id).messages


@router.post("/review", response_model=ReviewOut, dependencies=limited)
def review(
    body: ReviewRequest,
    repository: ReadyRepositoryDep,
    session: SessionDep,
    services: ServicesDep,
):
    files = {p: get_file(session, repository, p).content for p in dict.fromkeys(body.paths)}
    findings, tools = run_static_analysis(files, services.indexer.settings)
    if not body.include_ai:
        tools["llm"] = "not requested"
    elif not services.llm.configured:
        tools["llm"] = "not configured"
    else:
        suggestions, tools["llm"] = ai_review(files, services.llm, services.indexer.settings)
        findings += suggestions
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (f["origin"] != "static", order.get(f["severity"], 3), f["path"]))
    report = CodeReviewReport(
        repository_id=repository.id,
        commit_sha=repository.commit_sha,
        file_paths=list(files),
        findings=findings,
    )
    session.add(report)
    session.commit()
    return {
        "id": report.id,
        "file_paths": report.file_paths,
        "findings": findings,
        "tools": tools,
        "created_at": report.created_at,
    }


@router.get("/reviews", response_model=list[ReviewOut])
def reviews(repository: RepositoryDep, session: SessionDep):
    return session.scalars(
        select(CodeReviewReport)
        .where(CodeReviewReport.repository_id == repository.id)
        .order_by(CodeReviewReport.created_at.desc())
        .limit(20)
    ).all()


@router.post("/documentation", response_model=DocumentOut, dependencies=limited)
def documentation(
    body: DocumentRequest,
    repository: ReadyRepositoryDep,
    session: SessionDep,
    services: ServicesDep,
):
    files = load_sources(session, repository)
    title, content, ai_generated = generate_document(
        body.kind,
        f"{repository.owner}/{repository.name}",
        files,
        analyze_architecture(files),
        body.path,
        services.llm,
        services.indexer.settings,
    )
    document = GeneratedDocument(
        repository_id=repository.id,
        kind=DocumentKind(body.kind),
        title=title[:300],
        content=content,
        commit_sha=repository.commit_sha,
        ai_generated=ai_generated,
    )
    session.add(document)
    session.commit()
    return document


@router.get("/documentation", response_model=list[DocumentOut])
def documents(repository: RepositoryDep, session: SessionDep):
    return session.scalars(
        select(GeneratedDocument)
        .where(GeneratedDocument.repository_id == repository.id)
        .order_by(GeneratedDocument.created_at.desc())
        .limit(20)
    ).all()


@router.post("/tests", response_model=GeneratedTestOut, dependencies=limited)
def create_tests(
    body: GenerateTestsRequest,
    repository: ReadyRepositoryDep,
    session: SessionDep,
    services: ServicesDep,
):
    record = get_file(session, repository, body.path)
    code, notes = generate_tests(
        record.path, record.content, body.symbol, services.llm, services.indexer.settings
    )
    generated = GeneratedTest(
        repository_id=repository.id,
        file_path=record.path,
        symbol=body.symbol,
        code=code,
        code_sha256=hashlib.sha256(code.encode()).hexdigest(),
    )
    session.add(generated)
    session.commit()
    return GeneratedTestOut.model_validate(generated).model_copy(update={"notes": notes})


@router.post("/tests/{test_id}/run", response_model=GeneratedTestOut, dependencies=limited)
def run_tests(
    test_id: uuid.UUID,
    body: RunTestsRequest,
    repository: ReadyRepositoryDep,
    session: SessionDep,
    services: ServicesDep,
):
    generated = session.get(GeneratedTest, test_id)
    if generated is None or generated.repository_id != repository.id:
        raise NotFoundError("Generated test not found")
    if body.code_sha256 != generated.code_sha256:
        raise NotFoundError("The approved code does not match the stored test")
    files = {p: c for p, _, c in load_sources(session, repository) if p.endswith(".py")}
    result = services.sandbox.run(files, generated.code)
    generated.run_status, generated.run_output = result.status, result.output
    session.commit()
    return generated
