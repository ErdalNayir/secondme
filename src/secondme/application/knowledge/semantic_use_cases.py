"""Semantic search use cases: status and re-indexing (as a background job)."""

from dataclasses import dataclass

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import BusinessException

from secondme.application.jobs.service import JobService
from secondme.application.jobs.use_cases import job_view
from secondme.application.knowledge.semantic import SemanticIndex


@dataclass(slots=True)
class SemanticStatusQuery(Query):
    pass


class SemanticStatusHandler:
    def __init__(self, semantic: SemanticIndex):
        self._semantic = semantic

    async def handle(self, query: SemanticStatusQuery) -> dict:
        return {"available": self._semantic.available()}


@dataclass(slots=True)
class StartReindexCommand(Command):
    pass


class StartReindexHandler:
    def __init__(self, semantic: SemanticIndex, jobs: JobService):
        self._semantic = semantic
        self._jobs = jobs

    async def handle(self, command: StartReindexCommand) -> dict:
        if not self._semantic.available():
            raise BusinessException("Meaning-based search needs an embedding model: in Settings > Web search & "
                                    "meaning-based search, pick the provider AND type the embedding model's name "
                                    "(use 'Find models' to see what your server serves, e.g. bge-m3). "
                                    "Chat models can't create embeddings.")
        return job_view(await self._jobs.create("reindex", "Re-index library and memory", {}))
