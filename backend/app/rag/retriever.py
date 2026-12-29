"""Vector retrieval followed by a light, explainable re-ranking."""

import re
import uuid
from dataclasses import dataclass

from app.core.config import Settings
from app.embeddings.embedder import Embedder
from app.parsing.chunker import Chunk
from app.vectorstore.chroma import VectorStore

STOPWORDS = set(
    "the a an is are of in on to and or how does do what where which who why explain find "
    "this that with for it its be can i me show files file function code project".split()
)


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


def terms(text: str) -> set[str]:
    """Lower-cased words, with camelCase and snake_case split apart."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9]+", spaced)}
    return {w.removesuffix("s") if len(w) > 3 else w for w in words - STOPWORDS}


def rerank(question: str, candidates: list[tuple[Chunk, float]]) -> list[Hit]:
    """score = similarity + name overlap + content overlap - small test-file penalty."""
    wanted = terms(question)
    about_tests = "test" in wanted
    hits = []
    for chunk, similarity in candidates:
        score = similarity
        if wanted:
            names = terms(f"{chunk.path} {chunk.symbol}")
            score += 0.25 * len(wanted & names) / len(wanted)
            score += 0.10 * len(wanted & terms(chunk.content)) / len(wanted)
        short_name = chunk.symbol.rsplit(".", 1)[-1]
        if len(short_name) > 3 and re.search(rf"\b{re.escape(short_name)}\b", question):
            score += 0.2
        if not about_tests and re.search(r"(^|/)(tests?|__tests__)/|\.test\.|_test\.", chunk.path):
            score -= 0.08
        hits.append(Hit(chunk, round(score, 4)))
    return sorted(hits, key=lambda h: h.score, reverse=True)


class Retriever:
    def __init__(self, settings: Settings, embedder: Embedder, vectors: VectorStore) -> None:
        self.settings = settings
        self.embedder = embedder
        self.vectors = vectors

    def retrieve(self, repository_id: uuid.UUID, question: str) -> list[Hit]:
        embedding = self.embedder.embed([question])[0]
        candidates = self.vectors.query(repository_id, embedding, limit=40)
        hits = rerank(question, candidates)
        kept = [h for h in hits if h.score >= self.settings.retrieval_min_score]
        return kept[: self.settings.retrieval_top_k]
