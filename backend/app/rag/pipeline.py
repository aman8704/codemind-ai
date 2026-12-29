"""Question -> retrieve -> rank -> prompt -> LLM -> verified references."""

import re
import uuid
from dataclasses import dataclass, field

from app.core.config import Settings
from app.llm.client import LLM
from app.llm.prompts import CHAT_SYSTEM, fence
from app.parsing.chunker import Chunk
from app.rag.retriever import Hit, Retriever

NO_EVIDENCE = (
    "I could not find enough evidence in this repository to answer that. Try naming a file, "
    "function or feature that exists in the codebase."
)
OVERVIEW = re.compile(
    r"\b(architecture|overview|structure|organi[sz]ed|what (is|does) this)\b", re.I
)


@dataclass
class Answer:
    text: str
    sources: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def source_ref(chunk: Chunk, cited: bool, number: int) -> dict:
    return {
        "number": number,
        "path": chunk.path,
        "start_line": chunk.start_line,
        "end_line": chunk.end_line,
        "symbol": chunk.symbol or None,
        "cited": cited,
    }


def verify_answer(text: str, hits: list[Hit], known_names: str) -> Answer:
    """Removes citations to sources that do not exist and flags unknown identifiers."""
    cited: set[int] = set()
    warnings: list[str] = []

    def check(match: re.Match) -> str:
        numbers = [int(n) for n in re.findall(r"\d+", match.group())]
        valid = [n for n in numbers if 1 <= n <= len(hits)]
        cited.update(valid)
        return "".join(f"[{n}]" for n in valid)

    # Leave code blocks alone: list[0] is code, not a citation.
    parts = re.split(r"(```.*?```|`[^`\n]*`)", text, flags=re.DOTALL)
    for index in range(0, len(parts), 2):
        parts[index] = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", check, parts[index])
    text = "".join(parts)

    corpus = known_names + "\n".join(h.chunk.content for h in hits)
    mentioned = re.findall(r"`([A-Za-z_][\w./-]{2,}?)(?:\(\))?`", text)
    unknown = sorted(
        {m for m in mentioned if m not in corpus and m.rsplit(".", 1)[-1] not in corpus}
    )
    if unknown:
        warnings.append(
            "Not found in the retrieved code, so verify before trusting: " + ", ".join(unknown[:10])
        )
    if not cited:
        warnings.append("The answer cites no sources. Treat it with caution.")
    sources = [source_ref(h.chunk, n in cited, n) for n, h in enumerate(hits, start=1)]
    return Answer(text, sources, warnings)


class RAGPipeline:
    def __init__(self, settings: Settings, retriever: Retriever, llm: LLM) -> None:
        self.settings = settings
        self.retriever = retriever
        self.llm = llm

    def answer(
        self,
        repository_id: uuid.UUID,
        question: str,
        history: list[tuple[str, str]],
        paths: list[str],
        overview: list[Chunk],
    ) -> Answer:
        previous = next((text for role, text in reversed(history) if role == "user"), "")
        short_follow_up = len(question.split()) < 7
        query = f"{previous}\n{question}" if previous and short_follow_up else question

        hits = self.retriever.retrieve(repository_id, query)
        if OVERVIEW.search(question):
            hits = [Hit(c, 1.0) for c in overview] + hits
        if not hits:
            return Answer(NO_EVIDENCE)

        selected, used = [], 0
        for hit in hits[: self.settings.retrieval_top_k]:
            if selected and used + len(hit.chunk.content) > self.settings.max_context_chars:
                break
            selected.append(hit)
            used += len(hit.chunk.content)

        limit = self.settings.max_context_chars
        context = fence(
            [
                (
                    f"{h.chunk.path}:{h.chunk.start_line}-{h.chunk.end_line} {h.chunk.symbol}",
                    h.chunk.content[:limit],
                )
                for h in selected
            ]
        )
        past = "\n".join(f"{role}: {text[:500]}" for role, text in history[-4:])
        prompt = (
            f"{context}\n\nEarlier conversation:\n{past or '(none)'}\n\n"
            f"Question: {question}\n\nAnswer using only the sources, with [n] citations."
        )
        return verify_answer(
            self.llm.complete(CHAT_SYSTEM, prompt), selected, "\n".join(paths) + "\n"
        )
