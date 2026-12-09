"""SemanticIndex — embeddings for links, notes and memories (meaning-based search).

Configured per workspace in Settings (an OpenAI-compatible embeddings endpoint: OpenAI,
vLLM, Ollama...). Without it everything falls back to keyword search. Indexing is
best-effort: a failing embedding call never blocks saving.
"""

from __future__ import annotations

import hashlib

from loguru import logger

from secondme.application.common import progress
from secondme.application.common.interfaces import IEmbedder
from secondme.domain.entities import Embedding
from secondme.domain.repositories import EmbeddingRepository

MIN_SIMILARITY = 0.35


class SemanticIndex:
    def __init__(self, embeddings: EmbeddingRepository, embedder: IEmbedder):
        self._embeddings = embeddings
        self._embedder = embedder

    def available(self) -> bool:
        return self._embedder.available()

    async def index(self, owner_type: str, owner_id: str, text: str) -> bool:
        if not self.available() or not text.strip():
            return False
        model = self._embedder.model_name()
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        existing = await self._embeddings.get_for(owner_type, owner_id, model)
        if existing and existing.content_hash == digest:
            return False
        try:
            vector = (await self._embedder.embed([text[:8000]]))[0]
        except Exception as exc:
            logger.warning(f"Embedding failed for {owner_type} {owner_id}: {exc}")
            return False
        if existing:
            existing.vector, existing.content_hash = vector, digest
            await self._embeddings.update(existing)
        else:
            from uuid import uuid4

            await self._embeddings.add(Embedding(id=str(uuid4()), owner_type=owner_type, owner_id=owner_id,
                                                 model=model, vector=vector, content_hash=digest))
        return True

    async def remove(self, owner_type: str, owner_id: str) -> None:
        await self._embeddings.delete_for(owner_type, owner_id)

    async def scores(self, owner_type: str, query: str, limit: int = 50) -> dict[str, float]:
        """owner_id -> cosine similarity (only meaningful matches); {} when unavailable."""
        if not self.available() or not query.strip():
            return {}
        try:
            vector = (await self._embedder.embed([query[:2000]]))[0]
            nearest = await self._embeddings.nearest(owner_type, self._embedder.model_name(), vector, limit)
        except Exception as exc:
            logger.warning(f"Semantic search unavailable, using keywords only: {exc}")
            return {}
        return {owner_id: sim for owner_id, sim in nearest if sim >= MIN_SIMILARITY}

    async def reindex(self, items: list[tuple[str, str, str]]) -> dict:
        """(owner_type, owner_id, text) for everything; reports progress."""
        done = 0
        for number, (owner_type, owner_id, text) in enumerate(items, start=1):
            done += await self.index(owner_type, owner_id, text)
            if number % 10 == 0 or number == len(items):
                progress.emit("progress", f"Indexed {number}/{len(items)}", done=number, total=len(items))
        return {"total": len(items), "embedded": done, "model": self._embedder.model_name()}


def resource_text(resource) -> str:
    return f"{resource.title}\n{resource.summary}\n{' '.join(resource.tags)}\n{resource.content[:3000]}"


def memory_text(memory) -> str:
    return f"{memory.title}\n{memory.content}\n{' '.join(memory.tags)}"
