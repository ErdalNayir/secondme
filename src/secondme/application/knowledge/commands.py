"""Knowledge write-side use cases."""

from dataclasses import dataclass, field

from corewishlib.cqrs import Command
from corewishlib.exceptions import NotFoundException
from corewishlib.validation import Validator

from secondme.application.common.text import URL_PATTERN, normalize_tags
from secondme.application.common.views import resource_view
from secondme.application.knowledge.service import KnowledgeService
from secondme.domain.repositories import ResourceRepository


@dataclass(slots=True)
class SaveUrlCommand(Command):
    url: str
    note: str = ""
    tags: list[str] = field(default_factory=list)


class SaveUrlCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("url", lambda c: c.url).not_empty().must(
            lambda url: bool(URL_PATTERN.fullmatch(url.strip())), "must be a full http(s) URL"
        )


class SaveUrlHandler:
    def __init__(self, knowledge: KnowledgeService):
        self._knowledge = knowledge

    async def handle(self, command: SaveUrlCommand) -> dict:
        resource, created = await self._knowledge.save_url(command.url, note=command.note, tags=command.tags)
        return {"resource": resource_view(resource), "created": created}


@dataclass(slots=True)
class SaveNoteCommand(Command):
    title: str
    text: str
    tags: list[str] = field(default_factory=list)


class SaveNoteCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("text", lambda c: c.text).not_empty()


class SaveNoteHandler:
    def __init__(self, knowledge: KnowledgeService):
        self._knowledge = knowledge

    async def handle(self, command: SaveNoteCommand) -> dict:
        return resource_view(await self._knowledge.save_note(command.title, command.text, command.tags))


@dataclass(slots=True)
class UpdateResourceCommand(Command):
    resource_id: str
    changes: dict


class UpdateResourceHandler:
    EDITABLE = ("title", "summary", "content", "tags", "category", "url")

    def __init__(self, resources: ResourceRepository):
        self._resources = resources

    async def handle(self, command: UpdateResourceCommand) -> dict:
        resource = await self._resources.get_by_id(command.resource_id)
        if resource is None:
            raise NotFoundException("Resource not found")
        for key in self.EDITABLE:
            if key in command.changes and command.changes[key] is not None:
                value = command.changes[key]
                setattr(resource, key, normalize_tags(value) if key == "tags" else value)
        return resource_view(await self._resources.update(resource))


@dataclass(slots=True)
class DeleteResourceCommand(Command):
    resource_id: str


class DeleteResourceHandler:
    def __init__(self, resources: ResourceRepository):
        self._resources = resources

    async def handle(self, command: DeleteResourceCommand) -> bool:
        if not await self._resources.delete(command.resource_id):
            raise NotFoundException("Resource not found")
        return True


@dataclass(slots=True)
class OpenResourceCommand(Command):
    """Records that the user opened a resource (feeds habits + "forgotten" list)."""

    resource_id: str


class OpenResourceHandler:
    def __init__(self, resources: ResourceRepository, knowledge: KnowledgeService):
        self._resources = resources
        self._knowledge = knowledge

    async def handle(self, command: OpenResourceCommand) -> dict:
        resource = await self._resources.get_by_id(command.resource_id)
        if resource is None:
            raise NotFoundException("Resource not found")
        return resource_view(await self._knowledge.mark_opened(resource))


@dataclass(slots=True)
class RefreshResourceCommand(Command):
    """Re-fetch the page and re-summarize/tag it with the current AI model."""

    resource_id: str


class RefreshResourceHandler:
    def __init__(self, resources: ResourceRepository, knowledge: KnowledgeService):
        self._resources = resources
        self._knowledge = knowledge

    async def handle(self, command: RefreshResourceCommand) -> dict:
        resource = await self._resources.get_by_id(command.resource_id)
        if resource is None:
            raise NotFoundException("Resource not found")
        return resource_view(await self._knowledge.refresh(resource))


@dataclass(slots=True)
class ImportBookmarksCommand(Command):
    html: str


class ImportBookmarksHandler:
    def __init__(self, knowledge: KnowledgeService):
        self._knowledge = knowledge

    async def handle(self, command: ImportBookmarksCommand) -> dict:
        return await self._knowledge.import_bookmarks(command.html)
