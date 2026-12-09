"""List-notifications use case: the current person's latest notifications and unread count."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.common.scope import current_scope
from secondme.application.common.views import to_view
from secondme.domain.repositories import NotificationRepository


@dataclass(slots=True)
class ListNotificationsQuery(Query):
    unread_only: bool = False
    limit: int = 30


class ListNotificationsHandler:
    def __init__(self, notifications: NotificationRepository):
        self._notifications = notifications

    async def handle(self, query: ListNotificationsQuery) -> dict:
        user_id = current_scope().user_id
        items = await self._notifications.for_user(user_id, max(1, min(query.limit, 100)), query.unread_only)
        return {"items": [to_view(n) for n in items], "unread": await self._notifications.unread_count(user_id)}
