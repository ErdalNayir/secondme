"""Runtime settings use cases: model providers, defaults, limits."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import BusinessException

from secondme.application.common.interfaces import IModelProvider, ISettingsStore


def _public(settings: dict, models: IModelProvider) -> dict:
    """Never send API keys back to the UI: only whether one is set."""
    providers = []
    for provider in settings.get("providers", []):
        key = provider.get("api_key") or ""
        public = {k: v for k, v in provider.items() if k not in ("api_key", "ca_pem")}
        public["api_key_set"] = bool(key)
        public["api_key_hint"] = f"…{key[-4:]}" if len(key) > 8 else ""
        providers.append(public)
    return {
        "providers": providers,
        "default_provider_id": settings.get("default_provider_id", ""),
        "enrich_provider_id": settings.get("enrich_provider_id", ""),
        "ai_max_iterations": settings.get("ai_max_iterations", 8),
        "embedding_provider_id": settings.get("embedding_provider_id", ""),
        "embedding_model": settings.get("embedding_model", ""),
        "image_provider_id": settings.get("image_provider_id", ""),
        "image_model": settings.get("image_model", ""),
        "search_provider": settings.get("search_provider", ""),
        "search_url": settings.get("search_url", ""),
        "search_api_key_set": bool(settings.get("search_api_key")),
        "verify_answers": settings.get("verify_answers", True),
        "google_api_key_set": bool(settings.get("google_api_key")),
        "google_maps_api_key_set": bool(settings.get("google_maps_api_key")),
        "status": models.describe(),
    }


@dataclass(slots=True)
class GetSettingsQuery(Query):
    pass


class GetSettingsHandler:
    def __init__(self, store: ISettingsStore, models: IModelProvider):
        self._store = store
        self._models = models

    async def handle(self, query: GetSettingsQuery) -> dict:
        return _public(self._store.get(), self._models)


@dataclass(slots=True)
class UpdateSettingsCommand(Command):
    owner_only: ClassVar[bool] = True
    changes: dict


class UpdateSettingsHandler:
    def __init__(self, store: ISettingsStore, models: IModelProvider):
        self._store = store
        self._models = models

    async def handle(self, command: UpdateSettingsCommand) -> dict:
        try:
            settings = self._store.update(command.changes)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
        return _public(settings, self._models)


@dataclass(slots=True)
class SaveProviderCommand(Command):
    """Add (no id) or update a model provider."""

    owner_only: ClassVar[bool] = True

    provider: dict


class SaveProviderHandler:
    def __init__(self, store: ISettingsStore, models: IModelProvider):
        self._store = store
        self._models = models

    async def handle(self, command: SaveProviderCommand) -> dict:
        try:
            self._store.upsert_provider(command.provider)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
        return _public(self._store.get(), self._models)


@dataclass(slots=True)
class DeleteProviderCommand(Command):
    owner_only: ClassVar[bool] = True
    provider_id: str


class DeleteProviderHandler:
    def __init__(self, store: ISettingsStore, models: IModelProvider):
        self._store = store
        self._models = models

    async def handle(self, command: DeleteProviderCommand) -> dict:
        self._store.delete_provider(command.provider_id)
        return _public(self._store.get(), self._models)


@dataclass(slots=True)
class TestProviderCommand(Command):
    provider_id: str


class TestProviderHandler:
    def __init__(self, models: IModelProvider):
        self._models = models

    async def handle(self, command: TestProviderCommand) -> dict:
        return await self._models.test(command.provider_id)
