"""KnowledgeService — save, enrich, search and map everything the brain remembers.

Used by the knowledge use cases *and* by the agents' tools, so a URL saved
from chat goes through exactly the same path as one saved from the UI.
"""

from __future__ import annotations

from datetime import timedelta
from html.parser import HTMLParser
from uuid import uuid4

from loguru import logger

from corewishlib.ai import Agent
from corewishlib.utils import utc_now_naive

from secondme.application.activity.log import ActivityLog
from secondme.application.common.interfaces import IModelProvider, IWebFetcher
from secondme.application.common.text import (
    SEARCH_STOP,
    domain_of,
    first_sentences,
    guess_category,
    heuristic_tags,
    normalize_tags,
    parse_json_block,
    tokenize,
    truncate,
)
from secondme.domain.entities import Resource, Skill
from secondme.domain.entities.resource import KIND_NOTE, KIND_URL
from secondme.domain.repositories import ResourceRepository

ENRICH_PROMPT = (
    "You catalogue resources for a developer's personal knowledge base. "
    "Given a page title, URL and text, reply with ONLY a JSON object: "
    '{"title": str, "summary": str (1-2 sentences: what it is and what it is useful for), '
    '"tags": [3-6 short lowercase tags], "category": one of '
    '"library","ai-tool","repo","model","article","docs","video","paper","course","service","note"}'
)


class KnowledgeService:
    def __init__(
        self,
        resources: ResourceRepository,
        activity: ActivityLog,
        fetcher: IWebFetcher,
        models: IModelProvider,
        semantic=None,  # SemanticIndex | None (meaning-based search when configured)
    ):
        self._resources = resources
        self._activity = activity
        self._fetcher = fetcher
        self._models = models
        self.semantic = semantic

    async def _index(self, resource: Resource) -> None:
        if self.semantic is not None:
            from secondme.application.knowledge.semantic import resource_text

            await self.semantic.index("resource", resource.id, resource_text(resource))

    # -- saving ---------------------------------------------------------------

    async def save_url(
        self, url: str, note: str = "", tags: list[str] | None = None, source: str = "manual", fetch: bool = True,
    ) -> tuple[Resource, bool]:
        """Save a URL (fetch + enrich). Returns (resource, created); an existing URL is returned as-is."""
        url = url.strip()
        existing = await self._resources.get_by_url(url)
        if existing:
            return existing, False

        title, description, text = "", "", ""
        if fetch:
            page = await self._fetcher.fetch(url)
            title, description, text = page.title, page.description, page.text
        title = title or domain_of(url) or url
        summary, auto_tags, category = await self.enrich(title, f"{note}\n{description}\n{text}", url)
        if description and not self._models.online(self._models.enrich_provider_id):
            summary = first_sentences(description, 280)  # the page's own blurb beats nav text
        resource = Resource(
            id=str(uuid4()),
            kind=KIND_URL,
            title=truncate(title, 480),
            url=url,
            summary=summary or first_sentences(description or text),
            content=truncate(f"{note}\n\n{description}\n\n{text}".strip(), 20000),
            tags=normalize_tags((tags or []) + auto_tags),
            category=category,
            source=source,
        )
        await self._resources.add(resource)
        await self._index(resource)
        await self._activity.record("resource_saved", resource.title, resource_id=resource.id, url=url, source=source)
        return resource, True

    async def save_note(self, title: str, text: str, tags: list[str] | None = None, source: str = "manual") -> Resource:
        summary, auto_tags, _ = await self.enrich(title, text, "")
        resource = Resource(
            id=str(uuid4()),
            kind=KIND_NOTE,
            title=truncate(title or first_sentences(text, 60), 480),
            summary=summary or first_sentences(text),
            content=truncate(text, 20000),
            tags=normalize_tags((tags or []) + auto_tags),
            category="note",
            source=source,
        )
        await self._resources.add(resource)
        await self._index(resource)
        await self._activity.record("note_saved", resource.title, resource_id=resource.id, source=source)
        return resource

    async def refresh(self, resource: Resource) -> Resource:
        """Re-fetch (URLs) and re-enrich with the current model."""
        text = resource.content
        if resource.kind == KIND_URL:
            page = await self._fetcher.fetch(resource.url)
            if page.ok:
                resource.title = truncate(page.title or resource.title, 480)
                text = f"{page.description}\n\n{page.text}"
                resource.content = truncate(text, 20000)
        summary, tags, category = await self.enrich(resource.title, text, resource.url, use_llm=True)
        resource.summary = summary or resource.summary
        resource.tags = normalize_tags(resource.tags + tags)
        resource.category = category or resource.category
        await self._resources.update(resource)
        await self._index(resource)
        return resource

    async def enrich(self, title: str, text: str, url: str, use_llm: bool = True) -> tuple[str, list[str], str]:
        """(summary, tags, category) — from the LLM when online, else heuristics."""
        provider_id = self._models.enrich_provider_id or None  # cheap/local model for background work
        if use_llm and self._models.online(provider_id):
            try:
                agent = Agent(self._models.get_model(provider_id), system_prompt=ENRICH_PROMPT, max_iterations=1,
                              name="enricher")
                result = await agent.run(f"Title: {title}\nURL: {url}\n\nText:\n{truncate(text, 6000)}")
                data = parse_json_block(result.output)
                if isinstance(data, dict) and data.get("summary"):
                    return (
                        truncate(str(data.get("summary", "")), 600),
                        normalize_tags(data.get("tags")),
                        str(data.get("category") or guess_category(url, text))[:64],
                    )
            except Exception as exc:
                logger.warning(f"LLM enrichment failed, using heuristics: {exc}")
        return first_sentences(text, 280), heuristic_tags(title, text, url=url), guess_category(url, f"{title} {text}")

    async def import_bookmarks(self, html: str) -> dict:
        """Import a browser bookmarks export (Netscape HTML: Chrome, Edge, Firefox, Safari).

        Fast path: no page fetching. Bookmark folders become tags.
        Use "Refresh" on a resource later to fetch and enrich it fully.
        """
        parser = _BookmarkParser()
        parser.feed(html)
        imported = skipped = 0
        for url, title, folders in parser.bookmarks:
            if not url.lower().startswith(("http://", "https://")) or await self._resources.get_by_url(url):
                skipped += 1
                continue
            resource = Resource(
                id=str(uuid4()),
                kind=KIND_URL,
                title=truncate(title or domain_of(url), 480),
                url=url,
                summary="",
                content=title,
                tags=normalize_tags(folders + heuristic_tags(title, url=url, limit=4)),
                category=guess_category(url, title),
                source="bookmarks-import",
            )
            await self._resources.add(resource)
            imported += 1
        await self._activity.record("bookmarks_imported", f"{imported} bookmarks", imported=imported, skipped=skipped)
        return {"imported": imported, "skipped": skipped}

    # -- reading --------------------------------------------------------------

    async def search(self, query: str, limit: int = 8, tag: str | None = None) -> list[tuple[Resource, float]]:
        """Hybrid search: keyword relevance (title, tags, summary, content, URL) + meaning
        (embeddings, when the workspace has an embedding model) — so "parse PDF tables"
        also finds "extract data from documents"."""
        tokens = [t for t in tokenize(query) if len(t) > 1]
        # Drop filler words, but never end up with an empty query because of it.
        terms = [t for t in tokens if t not in SEARCH_STOP] or tokens
        meaning = await self.semantic.scores("resource", query, limit=60) if (self.semantic and terms) else {}
        scored: list[tuple[Resource, float]] = []
        for resource in await self._resources.list_all():
            if tag and tag not in resource.tags:
                continue
            if not terms:
                scored.append((resource, 0.0))
                continue
            title, summary = resource.title.lower(), resource.summary.lower()
            content, url = resource.content.lower(), resource.url.lower()
            tags = " ".join(resource.tags)
            score = 0.0
            for term in terms:
                score += 3 * (term in title) + 3 * (term in tags) + 2 * (term in summary)
                score += 1 * (term in content) + 1 * (term in url)
            score += meaning.get(resource.id, 0.0) * 10
            if score > 0:
                # small boost for things you actually use
                scored.append((resource, score + min(resource.open_count, 5) * 0.2))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:limit]

    async def mark_opened(self, resource: Resource) -> Resource:
        resource.open_count += 1
        resource.last_opened_at = utc_now_naive()
        await self._resources.update(resource)
        await self._activity.record("resource_opened", resource.title, resource_id=resource.id)
        return resource

    async def forgotten(self, limit: int = 5, older_than_days: int = 3) -> list[Resource]:
        """Saved a while ago and never opened since — the "I bookmarked it and forgot" list."""
        cutoff = utc_now_naive() - timedelta(days=older_than_days)
        items = [r for r in await self._resources.list_all() if r.open_count == 0 and r.created_at <= cutoff]
        return items[-limit:][::-1] if items else []

    async def graph(self, skills: list[Skill], max_resources: int = 300) -> dict:
        """Nodes/edges for the knowledge map: resources <-> tags <-> skills."""
        nodes: list[dict] = []
        edges: list[dict] = []
        tag_counts: dict[str, int] = {}
        for resource in (await self._resources.list_all())[:max_resources]:
            nodes.append({
                "id": f"r:{resource.id}", "label": resource.title, "type": resource.kind,
                "url": resource.url, "category": resource.category,
            })
            for tag in resource.tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
                edges.append({"source": f"r:{resource.id}", "target": f"t:{tag}"})
        for skill in skills:
            nodes.append({"id": f"s:{skill.id}", "label": skill.name, "type": "skill"})
            for trigger in normalize_tags(skill.triggers):
                if trigger in tag_counts:
                    edges.append({"source": f"s:{skill.id}", "target": f"t:{trigger}"})
        for tag, count in tag_counts.items():
            nodes.append({"id": f"t:{tag}", "label": tag, "type": "tag", "count": count})
        return {"nodes": nodes, "edges": edges}


class _BookmarkParser(HTMLParser):
    """Netscape bookmark file -> [(url, title, [folder names])]."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bookmarks: list[tuple[str, str, list[str]]] = []
        self._folders: list[str] = []
        self._pending_folder: str | None = None
        self._in_h3 = False
        self._in_a = False
        self._href = ""
        self._text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "h3":
            self._in_h3, self._text = True, ""
        elif tag == "a":
            self._in_a, self._text = True, ""
            self._href = dict(attrs).get("href", "") or ""
        elif tag == "dl" and self._pending_folder is not None:
            self._folders.append(self._pending_folder)
            self._pending_folder = None

    def handle_endtag(self, tag):
        if tag == "h3" and self._in_h3:
            self._in_h3 = False
            self._pending_folder = self._text.strip()
        elif tag == "a" and self._in_a:
            self._in_a = False
            # Browser root folders are noise as tags.
            skip = {"bookmarks bar", "bookmarks toolbar", "other bookmarks", "favorites bar", "bookmarks menu", "favorites"}
            folders = [f for f in self._folders if f and f.lower() not in skip]
            self.bookmarks.append((self._href.strip(), self._text.strip(), folders))
        elif tag == "dl" and self._folders:
            self._folders.pop()

    def handle_data(self, data):
        if self._in_h3 or self._in_a:
            self._text += data
