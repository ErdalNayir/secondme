"""Mark-notification-read use case (any role: it only touches the person's own notifications)."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.common.scope import current_scope
from secondme.domain.repositories import NotificationRepository


@dataclass(slots=True)
class MarkNotificationReadCommand(Command):
    personal: ClassVar[bool] = True  # allowed for viewers too
    audit: ClassVar[bool] = False
    notification_id: str


class MarkNotificationReadHandler:
    def __init__(self, notifications: NotificationRepository):
        self._notifications = notifications

    async def handle(self, command: MarkNotificationReadCommand) -> dict:
        user_id = current_scope().user_id
        await self._notifications.mark_read(user_id, command.notification_id)
        return {"unread": await self._notifications.unread_count(user_id)}
