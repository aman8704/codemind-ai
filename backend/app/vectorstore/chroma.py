"""ChromaDB storage: one collection per repository and embedding model."""

import hashlib
import uuid
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.parsing.chunker import Chunk


class VectorStore:
    def __init__(self, path: Path | None, model_name: str) -> None:
        config = ChromaSettings(anonymized_telemetry=False)
        self._client = (
            chromadb.PersistentClient(path=str(path), settings=config)
            if path
            else chromadb.EphemeralClient(settings=config)
        )
        self._model_tag = hashlib.sha256(model_name.encode()).hexdigest()[:8]

    def _name(self, repository_id: uuid.UUID) -> str:
        return f"repo_{repository_id.hex}_{self._model_tag}"

    def _collection(self, repository_id: uuid.UUID):
        return self._client.get_or_create_collection(
            self._name(repository_id),
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def replace_file(
        self,
        repository_id: uuid.UUID,
        path: str,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> None:
        collection = self._collection(repository_id)
        collection.delete(where={"path": path})
        if not chunks:
            return
        prefix = hashlib.sha256(path.encode()).hexdigest()[:24]
        collection.add(
            ids=[f"{prefix}:{i}" for i in range(len(chunks))],
            embeddings=embeddings,
            documents=[c.content for c in chunks],
            metadatas=[
                {
                    "path": c.path,
                    "start_line": c.start_line,
                    "end_line": c.end_line,
                    "kind": c.kind,
                    "symbol": c.symbol,
                    "class_name": c.class_name,
                }
                for c in chunks
            ],
        )

    def delete_file(self, repository_id: uuid.UUID, path: str) -> None:
        self._collection(repository_id).delete(where={"path": path})

    def query(
        self, repository_id: uuid.UUID, embedding: list[float], limit: int
    ) -> list[tuple[Chunk, float]]:
        """Returns (chunk, cosine similarity), most similar first."""
        collection = self._collection(repository_id)
        count = collection.count()
        if not count:
            return []
        result = collection.query(query_embeddings=[embedding], n_results=min(limit, count))
        return [
            (Chunk(content=document, **metadata), 1 - distance)
            for document, metadata, distance in zip(
                result["documents"][0],
                result["metadatas"][0],
                result["distances"][0],
                strict=True,
            )
        ]

    def delete_repository(self, repository_id: uuid.UUID) -> None:
        prefix = f"repo_{repository_id.hex}_"
        for collection in self._client.list_collections():
            if collection.name.startswith(prefix):
                self._client.delete_collection(collection.name)
