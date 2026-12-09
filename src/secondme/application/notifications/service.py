"""Notifier — alarms for a person: shown as a pop-up in the app, kept under the bell, and (on the
desktop) as an operating-system pop-up from the tray icon when the window is closed."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import ClassVar
from uuid import uuid4

from loguru import logger

from corewishlib.utils import utc_now_naive

from secondme.application.common.scope import ROLE_OWNER
from secondme.domain.entities import Notification
from secondme.domain.repositories import MembershipRepository, NotificationRepository


class Notifier:
    # Called for every new notification (the tray turns warnings/errors into OS pop-ups).
    listeners: ClassVar[list[Callable[[Notification], None]]] = []

    def __init__(self, repository: NotificationRepository, memberships: MembershipRepository):
        self._repository = repository
        self._memberships = memberships

    async def notify(self, user_id: str, level: str, title: str, body: str = "", link: str = "",
                     workspace_id: str = "", dedupe_minutes: int = 0) -> Notification | None:
        """Never raises. dedupe_minutes: skip when the same title went to this person recently."""
        if not user_id:
            return None
        try:
            if dedupe_minutes and await self._repository.exists_since(
                    user_id, title[:300], utc_now_naive() - timedelta(minutes=dedupe_minutes)):
                return None
            notification = Notification(id=str(uuid4()), user_id=user_id, level=level, title=title[:300],
                                        body=body[:2000], link=link[:300], workspace_id=workspace_id)
            await self._repository.add(notification)
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning(f"Could not store notification '{title}': {exc}")
            return None
        for listener in list(self.listeners):
            try:
                listener(notification)
            except Exception:  # a listener (tray) must never break the caller
                pass
        return notification

    async def notify_owners(self, workspace_id: str, level: str, title: str, body: str = "", link: str = "",
                            exclude_user: str = "") -> None:
        """Every owner of a workspace except the person who caused it (they already know)."""
        for membership in await self._memberships.for_workspace(workspace_id):
            if membership.role == ROLE_OWNER and membership.user_id != exclude_user:
                await self.notify(membership.user_id, level, title, body, link, workspace_id)
