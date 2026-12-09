"""Knowledge read-side use cases."""

from dataclasses import dataclass

from corewishlib.cqrs import Query
from corewishlib.exceptions import NotFoundException

from secondme.application.common.paging import paginate
from secondme.application.common.views import resource_view, to_view
from secondme.application.knowledge.service import KnowledgeService
from secondme.domain.repositories import MemoryRepository, ResourceRepository, SkillRepository


@dataclass(slots=True)
class ListResourcesQuery(Query):
    q: str = ""
    tag: str = ""
    limit: int = 200
    page: int = 0  # 0 = the first `limit` results, unpaged
    page_size: int = 0


class ListResourcesHandler:
    def __init__(self, knowledge: KnowledgeService):
        self._knowledge = knowledge

    async def handle(self, query: ListResourcesQuery) -> dict:
        limit = 10000 if query.page > 0 else query.limit  # paging needs the full count
        hits = await self._knowledge.search(query.q, limit=limit, tag=query.tag or None)
        page = paginate(hits, query.page, query.page_size)
        page["items"] = [resource_view(r, score if query.q else None) for r, score in page["items"]]
        return page


@dataclass(slots=True)
class GetResourceQuery(Query):
    resource_id: str


class GetResourceHandler:
    def __init__(self, resources: ResourceRepository):
        self._resources = resources

    async def handle(self, query: GetResourceQuery) -> dict:
        resource = await self._resources.get_by_id(query.resource_id)
        if resource is None:
            raise NotFoundException("Resource not found")
        return to_view(resource)


@dataclass(slots=True)
class KnowledgeGraphQuery(Query):
    """Nodes and edges for the knowledge map."""


class KnowledgeGraphHandler:
    def __init__(self, knowledge: KnowledgeService, skills: SkillRepository, memories: MemoryRepository):
        self._knowledge = knowledge
        self._skills = skills
        self._memories = memories

    async def handle(self, query: KnowledgeGraphQuery) -> dict:
        graph = await self._knowledge.graph(await self._skills.list_all())
        node_ids = {n["id"] for n in graph["nodes"]}
        for memory in (await self._memories.list_for(None))[:300]:
            graph["nodes"].append({"id": f"m:{memory.id}", "label": memory.title or memory.content[:60],
                                   "type": "memory", "kind": memory.kind, "content": memory.content[:600]})
            project_id = f"p:{memory.project or '(global)'}"
            if project_id not in node_ids:
                node_ids.add(project_id)
                graph["nodes"].append({"id": project_id, "label": memory.project or "(global)", "type": "project"})
            graph["edges"].append({"source": f"m:{memory.id}", "target": project_id})
            for tag in memory.tags:
                if f"t:{tag}" in node_ids:
                    graph["edges"].append({"source": f"m:{memory.id}", "target": f"t:{tag}"})
        return graph
