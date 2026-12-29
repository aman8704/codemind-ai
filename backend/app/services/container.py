"""Builds the long-lived components once. Tests pass fakes in."""

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.embeddings.embedder import Embedder, SentenceTransformerEmbedder
from app.ingestion.github import GitHubClient
from app.llm.client import LLM, OpenAICompatibleLLM
from app.rag.pipeline import RAGPipeline
from app.rag.retriever import Retriever
from app.sandbox.runner import DockerSandbox
from app.services.indexing import Indexer
from app.vectorstore.chroma import VectorStore


@dataclass
class Services:
    github: GitHubClient
    vectors: VectorStore
    llm: LLM
    indexer: Indexer
    rag: RAGPipeline
    sandbox: DockerSandbox


def build_services(
    settings: Settings,
    session_factory: sessionmaker[Session],
    *,
    github: GitHubClient | None = None,
    embedder: Embedder | None = None,
    llm: LLM | None = None,
    inline_jobs: bool = False,
) -> Services:
    token = settings.github_token.get_secret_value() if settings.github_token else None
    github = github or GitHubClient(token)
    embedder = embedder or SentenceTransformerEmbedder(settings.embedding_model)
    llm = llm or OpenAICompatibleLLM(settings)
    vectors = VectorStore(settings.data_dir / "chroma", embedder.model_name)
    return Services(
        github=github,
        vectors=vectors,
        llm=llm,
        indexer=Indexer(settings, session_factory, github, embedder, vectors, inline=inline_jobs),
        rag=RAGPipeline(settings, Retriever(settings, embedder, vectors), llm),
        sandbox=DockerSandbox(settings),
    )
