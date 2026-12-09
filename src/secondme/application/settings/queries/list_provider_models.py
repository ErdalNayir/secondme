"""List-provider-models use case: which models a provider serves (to pick chat / embedding models)."""

from dataclasses import dataclass

from corewishlib.cqrs import Query
from corewishlib.exceptions import AuthorizationException, BusinessException

from secondme.application.common.interfaces import IModelCatalog
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class ListProviderModelsQuery(Query):
    provider_id: str


class ListProviderModelsHandler:
    def __init__(self, catalog: IModelCatalog):
        self._catalog = catalog

    async def handle(self, query: ListProviderModelsQuery) -> dict:
        if not current_scope().is_owner:
            raise AuthorizationException("Only the workspace owner can inspect providers")
        try:
            models = await self._catalog.list_models(query.provider_id)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
        return {"items": models, "embedding": [m["id"] for m in models if m["embedding"]]}
