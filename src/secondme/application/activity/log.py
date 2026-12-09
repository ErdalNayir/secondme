"""ActivityLog — one place every feature writes its history to."""

from uuid import uuid4

from loguru import logger

from secondme.domain.entities import ActivityEvent
from secondme.domain.repositories import ActivityRepository


class ActivityLog:
    def __init__(self, repository: ActivityRepository):
        self._repository = repository

    async def record(self, kind: str, subject: str, **detail) -> None:
        """Append an event; history must never break the feature that writes it."""
        try:
            await self._repository.add(ActivityEvent(id=str(uuid4()), kind=kind, subject=subject[:500], detail=detail))
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning(f"Could not record activity '{kind}': {exc}")
