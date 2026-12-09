"""WatchService — "tell me when ..." alarms, checked in the background.

A watch runs a search on a connected service (Gmail, Outlook, Azure DevOps work items assigned
to me, GitHub issues of a repo) every couple of minutes. Items it hasn't seen before become a
notification (in-app pop-up, bell, OS pop-up from the tray). The first check only remembers what
already exists, so you are alerted about NEW things only.
"""

from __future__ import annotations

from uuid import uuid4

from loguru import logger

from corewishlib.exceptions import BusinessException, NotFoundException
from corewishlib.utils import utc_now_naive

from secondme.application.common.scope import Scope, current_scope, use_scope
from secondme.domain.entities import Watch
from secondme.domain.entities.automation import WATCH_KINDS
from secondme.domain.repositories import MembershipRepository, WatchRepository

KIND_SERVICE = {"gmail": "google", "outlook": "microsoft", "devops_work_items": "azure_devops", "github_issues": "github",
                "youtube_channel": "youtube"}
KIND_LINK = {"gmail": "https://mail.google.com/mail/u/0/#inbox/", "outlook": "", "devops_work_items": "", "github_issues": ""}
MAX_SEEN = 300


class WatchService:
    def __init__(self, watches: WatchRepository, memberships: MembershipRepository, connectors, notifier):
        self._watches = watches
        self._memberships = memberships
        self._connectors = connectors
        self._notifier = notifier

    # -- manage (current person) ---------------------------------------------------------

    async def create(self, kind: str, label: str, query: str = "", connection: str = "") -> Watch:
        if kind not in WATCH_KINDS:
            raise BusinessException(f"kind must be one of {', '.join(WATCH_KINDS)}")
        if kind == "github_issues" and "/" not in query:
            raise BusinessException("For GitHub, the query is the repository: owner/name")
        if kind in ("gmail", "outlook") and not query.strip():
            raise BusinessException("Say what to watch for, e.g. from:bank@example.com or subject:invoice")
        if kind == "youtube_channel" and not query.strip():
            raise BusinessException("Give the YouTube channel: @handle or name")
        watch = Watch(id=str(uuid4()), kind=kind, label=(label or query or kind).strip()[:200], query=query.strip()[:500],
                      connection=connection.strip()[:120])
        items = await self._fetch(watch)  # remember what exists now: only NEW items alert
        watch.seen_ids = [i["id"] for i in items][:MAX_SEEN]
        watch.last_checked_at = utc_now_naive()
        await self._watches.add(watch)
        return watch

    async def mine(self) -> list[Watch]:
        user_id = current_scope().user_id
        return [w for w in await self._watches.list_all() if w.created_by == user_id]

    async def delete(self, watch_id: str) -> None:
        watch = await self._watches.get_by_id(watch_id)
        if watch is None or watch.created_by != current_scope().user_id:
            raise NotFoundException("Watch not found")
        await self._watches.delete(watch_id)

    async def set_active(self, watch_id: str, active: bool) -> Watch:
        watch = await self._watches.get_by_id(watch_id)
        if watch is None or watch.created_by != current_scope().user_id:
            raise NotFoundException("Watch not found")
        watch.active = active
        return await self._watches.update(watch)

    # -- background ------------------------------------------------------------------------

    async def check_all(self) -> int:
        """Check every active watch as its owner; returns how many alerts were sent."""
        alerts = 0
        for watch in await self._watches.all_active():
            membership = await self._memberships.get(watch.workspace_id, watch.created_by)
            if membership is None:
                continue
            with use_scope(Scope(user_id=watch.created_by, workspace_id=watch.workspace_id, role=membership.role)):
                alerts += await self._check(watch)
        return alerts

    async def _check(self, watch: Watch) -> int:
        try:
            items = await self._fetch(watch)
            watch.last_error = ""
        except Exception as exc:  # keep checking the others; show the problem on the watch
            watch.last_error, items = str(exc)[:500], []
            logger.warning(f"Watch '{watch.label}' failed: {exc}")
        seen = set(watch.seen_ids)
        new = [i for i in items if i["id"] not in seen]
        for item in reversed(new[:10]):  # oldest first, at most 10 per check
            await self._notifier.notify(watch.created_by, "info", f"{watch.label}: {item['title']}"[:300],
                                        item.get("detail", "")[:500], item.get("url", "") or "#/watches",
                                        watch.workspace_id)
        if new:
            watch.hits += len(new)
            watch.seen_ids = ([i["id"] for i in new] + watch.seen_ids)[:MAX_SEEN]
        watch.last_checked_at = utc_now_naive()
        await self._watches.save_unscoped(watch)
        return len(new)

    async def _fetch(self, watch: Watch) -> list[dict]:
        """Current matches as [{id, title, detail, url}]."""
        if watch.kind == "youtube_channel":  # a Google API key is enough; otherwise the signed-in Google account
            source = self._connectors.google_api() if self._connectors._google_keys()[0] else await self._connectors.use("google")
            latest = await source.youtube_channel_latest(watch.query, 10)
            return [{"id": v["video_id"], "title": v["title"], "detail": f"New video on {latest['channel']}",
                     "url": v["url"]} for v in latest["videos"]]
        client = await self._connectors.use(KIND_SERVICE[watch.kind], watch.connection)
        if watch.kind == "gmail":
            mails = await client.gmail_search(f"{watch.query} newer_than:7d", 20)
            return [{"id": m["id"], "title": m.get("subject") or "(no subject)", "detail": f"{m.get('from', '')} — {m.get('snippet', '')}",
                     "url": KIND_LINK["gmail"] + m["id"]} for m in mails]
        if watch.kind == "outlook":
            mails = await client.mail_search(watch.query, 20)
            return [{"id": m["id"], "title": m.get("subject") or "(no subject)", "detail": f"{m.get('from', '')} — {m.get('preview', '')}",
                     "url": m.get("url", "")} for m in mails]
        if watch.kind == "devops_work_items":
            items = await client.my_work_items(watch.query)
            return [{"id": str(w["id"]), "title": f"#{w['id']} {w['title']}", "detail": f"{w['type']} · {w['state']}",
                     "url": w.get("url", "")} for w in items]
        issues = await client.issues(watch.query, "open", 30)
        return [{"id": str(i["number"]), "title": f"#{i['number']} {i['title']}", "detail": f"by {i['author']}",
                 "url": i["url"]} for i in issues]
