import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AnalyzeRequest(BaseModel):
    url: str = Field(max_length=300)


class RepositoryOut(ORMModel):
    id: uuid.UUID
    owner: str
    name: str
    url: str
    description: str | None
    default_branch: str | None
    commit_sha: str | None
    languages: dict[str, int]
    file_count: int
    skipped: dict[str, int]
    status: str
    error_message: str | None


class JobOut(ORMModel):
    id: uuid.UUID
    status: str
    total_files: int
    processed_files: int
    errors: list[dict[str, str]]


class AnalyzeResponse(BaseModel):
    repository: RepositoryOut
    job: JobOut


class StatusOut(BaseModel):
    status: str
    error_message: str | None
    job: JobOut | None


class FileOut(ORMModel):
    path: str
    language: str | None
    size_bytes: int


class FileContentOut(FileOut):
    content: str


class SymbolOut(BaseModel):
    name: str
    kind: str
    start_line: int
    end_line: int


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    session_id: uuid.UUID | None = None


class SourceRef(BaseModel):
    number: int
    path: str
    start_line: int
    end_line: int
    symbol: str | None
    cited: bool


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    answer: str
    sources: list[SourceRef]
    warnings: list[str]


class SessionOut(ORMModel):
    id: uuid.UUID
    title: str
    created_at: datetime


class MessageOut(ORMModel):
    role: str
    content: str
    sources: list[dict[str, Any]]


class ReviewRequest(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=10)
    include_ai: bool = True


class FindingOut(BaseModel):
    origin: Literal["static", "ai"]
    tool: str
    rule: str | None
    category: str
    severity: str
    path: str
    line: int
    title: str
    explanation: str
    suggestion: str | None


class ReviewOut(BaseModel):
    id: uuid.UUID
    file_paths: list[str]
    findings: list[FindingOut]
    tools: dict[str, str] = {}
    created_at: datetime


class DocumentRequest(BaseModel):
    kind: Literal["readme", "api", "code", "architecture", "onboarding"]
    path: str | None = Field(default=None, max_length=1024)


class DocumentOut(ORMModel):
    id: uuid.UUID
    kind: str
    title: str
    content: str
    ai_generated: bool
    created_at: datetime


class GenerateTestsRequest(BaseModel):
    path: str = Field(max_length=1024)
    symbol: str = Field(max_length=300)


class GeneratedTestOut(ORMModel):
    id: uuid.UUID
    file_path: str
    symbol: str
    code: str
    code_sha256: str
    run_status: str | None
    run_output: str | None
    notes: str = ""


class RunTestsRequest(BaseModel):
    approved: Literal[True]
    code_sha256: str = Field(min_length=64, max_length=64)
