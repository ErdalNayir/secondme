"""Mark-all-notifications-read use case."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.common.scope import current_scope
from secondme.domain.repositories import NotificationRepository


@dataclass(slots=True)
class MarkAllNotificationsReadCommand(Command):
    personal: ClassVar[bool] = True  # allowed for viewers too
    audit: ClassVar[bool] = False


class MarkAllNotificationsReadHandler:
    def __init__(self, notifications: NotificationRepository):
        self._notifications = notifications

    async def handle(self, command: MarkAllNotificationsReadCommand) -> dict:
        changed = await self._notifications.mark_read(current_scope().user_id)
        return {"marked": changed, "unread": 0}
