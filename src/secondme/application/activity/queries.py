"""Activity read-side: feed, dashboard and work-habit stats."""

from collections import Counter
from dataclasses import dataclass
from datetime import timedelta

from corewishlib.cqrs import Query
from corewishlib.utils import utc_now_naive

from secondme.application.common.interfaces import IModelProvider
from secondme.application.common.views import resource_view, to_view
from secondme.application.knowledge.service import KnowledgeService
from secondme.domain.repositories import (
    ActivityRepository,
    AgentRepository,
    MemoryRepository,
    ResourceRepository,
    SkillRepository,
    TeamRepository,
)


@dataclass(slots=True)
class ActivityFeedQuery(Query):
    limit: int = 50
    kind: str = ""


class ActivityFeedHandler:
    def __init__(self, activity: ActivityRepository):
        self._activity = activity

    async def handle(self, query: ActivityFeedQuery) -> list[dict]:
        return [to_view(e) for e in await self._activity.list_recent(limit=query.limit, kind=query.kind or None)]


@dataclass(slots=True)
class DashboardQuery(Query):
    days: int = 14


class DashboardHandler:
    def __init__(
        self,
        resources: ResourceRepository,
        skills: SkillRepository,
        agents: AgentRepository,
        teams: TeamRepository,
        activity: ActivityRepository,
        knowledge: KnowledgeService,
        models: IModelProvider,
        memories: MemoryRepository,
    ):
        self._memories = memories
        self._resources = resources
        self._skills = skills
        self._agents = agents
        self._teams = teams
        self._activity = activity
        self._knowledge = knowledge
        self._models = models

    async def handle(self, query: DashboardQuery) -> dict:
        resources = await self._resources.list_all()
        events = await self._activity.list_recent(limit=2000)
        since = utc_now_naive() - timedelta(days=query.days)
        recent = [e for e in events if e.created_at >= since]

        tag_counter = Counter(tag for r in resources for tag in r.tags)
        category_counter = Counter(r.category or "other" for r in resources)
        day_counter = Counter(e.created_at.date().isoformat() for e in recent)
        days = [(utc_now_naive() - timedelta(days=offset)).date().isoformat() for offset in range(query.days - 1, -1, -1)]
        hour_counter = Counter(e.created_at.hour for e in events)  # UTC hours

        return {
            "ai": self._models.describe(),
            "totals": {
                "resources": sum(1 for r in resources if r.kind == "url"),
                "notes": sum(1 for r in resources if r.kind == "note"),
                "skills": len(await self._skills.list_all()),
                "agents": len(await self._agents.list_all()),
                "teams": len(await self._teams.list_all()),
                "memories": len(await self._memories.list_for(None)),
                "events": len(events),
            },
            "top_tags": tag_counter.most_common(15),
            "categories": category_counter.most_common(),
            "activity_by_day": [{"day": d, "count": day_counter.get(d, 0)} for d in days],
            "activity_by_kind": Counter(e.kind for e in recent).most_common(),
            "busiest_hours_utc": [h for h, _ in hour_counter.most_common(3)],
            "most_used": [resource_view(r) for r in sorted(resources, key=lambda r: r.open_count, reverse=True)[:5]
                          if r.open_count > 0],
            "forgotten": [resource_view(r) for r in await self._knowledge.forgotten(limit=5)],
            "recent": [resource_view(r) for r in resources[:6]],
        }
