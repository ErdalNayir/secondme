"""Microsoft 365 (Outlook mail, Calendar, OneDrive) through Microsoft Graph.

Sign-in: OAuth 2.0 authorization code + PKCE (Microsoft identity platform). Like Google, an admin
registers SecondMe once (Entra ID > App registrations, platform "Mobile and desktop applications",
redirect URI shown on the Connections page) — no client secret needed for that public-client setup.
Then everyone just clicks "Sign in with Microsoft".

Microsoft rotates refresh tokens: every new one is handed to `on_refresh` so the connection keeps
working beyond the first token's lifetime.
"""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.parse import quote, urlencode

import httpx

from secondme.infrastructure.connectors.clients import TIMEOUT, ConnectorError, _call
from secondme.infrastructure.security import decrypt_secret, encrypt_secret

GRAPH = "https://graph.microsoft.com/v1.0"
MS_SCOPES = ("openid", "email", "offline_access", "User.Read", "Mail.ReadWrite", "Mail.Send", "Calendars.ReadWrite",
             "Files.Read")
RECONNECT = " — reconnect Microsoft in Connections (or ask your Microsoft 365 admin to allow SecondMe)"


def _authority(tenant: str) -> str:
    return f"https://login.microsoftonline.com/{tenant or 'common'}/oauth2/v2.0"


def microsoft_auth_url(client_id: str, tenant: str, redirect_uri: str, state: str, challenge: str) -> str:
    return _authority(tenant) + "/authorize?" + urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": redirect_uri, "response_mode": "query",
        "scope": " ".join(MS_SCOPES), "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        "prompt": "select_account"})


async def microsoft_exchange(client_id: str, client_secret: str, tenant: str, code: str, redirect_uri: str,
                             verifier: str, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    form = {"client_id": client_id, "grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
            "code_verifier": verifier, "scope": " ".join(MS_SCOPES)}
    if client_secret:
        form["client_secret"] = client_secret
    async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as c:
        return await _call("Microsoft", c, "POST", _authority(tenant) + "/token", data=form)


class MicrosoftClient:
    def __init__(self, client_id: str, client_secret: str, tenant: str, refresh_token: str,
                 on_refresh: Callable[[str], Awaitable[None]] | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        self._app = (client_id, client_secret, tenant)
        self._refresh = refresh_token
        self._on_refresh = on_refresh
        self._transport = transport
        self._access = ("", 0.0)

    async def _token(self) -> str:
        token, expires = self._access
        if token and time.time() < expires - 60:
            return token
        client_id, secret, tenant = self._app
        form = {"client_id": client_id, "grant_type": "refresh_token", "refresh_token": self._refresh,
                "scope": " ".join(MS_SCOPES)}
        if secret:
            form["client_secret"] = secret
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=self._transport) as c:
            data = await _call("Microsoft", c, "POST", _authority(tenant) + "/token", data=form)
        self._access = (data["access_token"], time.time() + int(data.get("expires_in", 3600)))
        if data.get("refresh_token") and data["refresh_token"] != self._refresh:
            self._refresh = data["refresh_token"]
            if self._on_refresh:
                await self._on_refresh(self._refresh)
        return data["access_token"]

    async def _graph(self, method: str, path: str, *, params: dict | None = None, body: dict | None = None,
                     headers: dict | None = None, service: str = "Outlook"):
        auth = {"Authorization": f"Bearer {await self._token()}", **(headers or {})}
        async with httpx.AsyncClient(timeout=TIMEOUT, headers=auth, transport=self._transport) as c:
            try:
                return await _call(service, c, method, GRAPH + path, params=params, json=body)
            except ConnectorError as exc:
                raise ConnectorError(service, exc.status, str(exc) + (RECONNECT if exc.status == 403 else "")) from exc

    # identity
    async def whoami(self) -> str:
        me = await self._graph("GET", "/me", params={"$select": "mail,userPrincipalName"})
        return me.get("mail") or me.get("userPrincipalName", "")

    # mail
    _MAIL_FIELDS = "id,subject,from,receivedDateTime,isRead,bodyPreview,hasAttachments,webLink"

    def _mail(self, m: dict) -> dict:
        sender = ((m.get("from") or {}).get("emailAddress") or {})
        return {"id": m["id"], "subject": m.get("subject", ""), "from": f"{sender.get('name', '')} <{sender.get('address', '')}>",
                "received": m.get("receivedDateTime", ""), "unread": not m.get("isRead", True),
                "preview": m.get("bodyPreview", "")[:300], "attachments": m.get("hasAttachments", False),
                "url": m.get("webLink", "")}

    async def mail_recent(self, limit: int = 10, unread_only: bool = False, folder: str = "inbox") -> list[dict]:
        params = {"$top": max(1, min(limit, 50)), "$select": self._MAIL_FIELDS, "$orderby": "receivedDateTime desc"}
        if unread_only:
            params["$filter"] = "isRead eq false"
        data = await self._graph("GET", f"/me/mailFolders/{quote(folder, safe='')}/messages", params=params)
        return [self._mail(m) for m in data.get("value", [])]

    async def mail_search(self, query: str, limit: int = 10) -> list[dict]:
        """Outlook search (words, from:name, subject:word...)."""
        data = await self._graph("GET", "/me/messages", params={
            "$search": f'"{query.replace(chr(34), "")}"', "$top": max(1, min(limit, 50)), "$select": self._MAIL_FIELDS})
        return [self._mail(m) for m in data.get("value", [])]

    async def mail_read(self, message_id: str) -> dict:
        m = await self._graph("GET", f"/me/messages/{quote(message_id, safe='')}",
                              params={"$select": self._MAIL_FIELDS + ",body,toRecipients,ccRecipients"},
                              headers={"Prefer": 'outlook.body-content-type="text"'})
        mail = self._mail(m)
        mail["to"] = [r["emailAddress"]["address"] for r in m.get("toRecipients", [])]
        mail["body"] = ((m.get("body") or {}).get("content") or "")[:12000]
        return mail

    @staticmethod
    def _recipients(addresses: str) -> list[dict]:
        return [{"emailAddress": {"address": a.strip()}} for a in addresses.split(",") if "@" in a]

    async def mail_send(self, to: str, subject: str, body: str, cc: str = "") -> dict:
        await self._graph("POST", "/me/sendMail", body={"message": {
            "subject": subject, "body": {"contentType": "Text", "content": body},
            "toRecipients": self._recipients(to), "ccRecipients": self._recipients(cc)}, "saveToSentItems": True})
        return {"to": to, "subject": subject}

    async def mail_reply(self, message_id: str, body: str) -> dict:
        await self._graph("POST", f"/me/messages/{quote(message_id, safe='')}/reply", body={"comment": body})
        return {"replied_to": message_id}

    async def mail_draft(self, to: str, subject: str, body: str, cc: str = "") -> dict:
        m = await self._graph("POST", "/me/messages", body={
            "subject": subject, "body": {"contentType": "Text", "content": body},
            "toRecipients": self._recipients(to), "ccRecipients": self._recipients(cc)})
        return {"id": m.get("id", ""), "url": m.get("webLink", ""), "note": "Saved in Outlook > Drafts (not sent)"}

    # calendar
    async def calendar_events(self, days: int = 7) -> list[dict]:
        from datetime import UTC, datetime, timedelta

        now = datetime.now(UTC)
        data = await self._graph("GET", "/me/calendarView", service="Outlook Calendar", params={
            "startDateTime": now.isoformat(), "endDateTime": (now + timedelta(days=max(1, min(days, 90)))).isoformat(),
            "$orderby": "start/dateTime", "$top": 50,
            "$select": "subject,start,end,location,attendees,webLink,isOnlineMeeting,onlineMeeting"})
        return [{"summary": e.get("subject", ""), "start": (e.get("start") or {}).get("dateTime", ""),
                 "end": (e.get("end") or {}).get("dateTime", ""),
                 "location": (e.get("location") or {}).get("displayName", ""),
                 "attendees": [a["emailAddress"]["address"] for a in e.get("attendees", [])][:20],
                 "online_meeting": ((e.get("onlineMeeting") or {}).get("joinUrl", "")), "url": e.get("webLink", "")}
                for e in data.get("value", [])]

    async def calendar_create_event(self, summary: str, start: str, end: str, description: str = "",
                                    attendees: list[str] | None = None, timezone: str = "Turkey Standard Time",
                                    online_meeting: bool = False) -> dict:
        event = await self._graph("POST", "/me/events", service="Outlook Calendar", body={
            "subject": summary, "body": {"contentType": "Text", "content": description},
            "start": {"dateTime": start, "timeZone": timezone}, "end": {"dateTime": end, "timeZone": timezone},
            "attendees": [{"emailAddress": {"address": a}, "type": "required"} for a in (attendees or []) if "@" in a],
            "isOnlineMeeting": online_meeting})
        return {"id": event.get("id", ""), "url": event.get("webLink", ""), "summary": summary}

    # OneDrive
    async def onedrive_search(self, query: str, limit: int = 10) -> list[dict]:
        safe = query.replace("'", "''")
        data = await self._graph("GET", f"/me/drive/root/search(q='{quote(safe, safe='')}')", service="OneDrive",
                                 params={"$top": max(1, min(limit, 50)),
                                         "$select": "id,name,webUrl,lastModifiedDateTime,size,file"})
        return [{"id": f["id"], "name": f.get("name", ""), "url": f.get("webUrl", ""),
                 "modified": f.get("lastModifiedDateTime", ""), "size": f.get("size", 0),
                 "type": ((f.get("file") or {}).get("mimeType", "folder"))} for f in data.get("value", [])]

    async def onedrive_read(self, item_id: str) -> dict:
        meta = await self._graph("GET", f"/me/drive/items/{quote(item_id, safe='')}", service="OneDrive",
                                 params={"$select": "name,webUrl,file,size"})
        mime = (meta.get("file") or {}).get("mimeType", "")
        if not (mime.startswith("text/") or mime in ("application/json", "application/xml")) or meta.get("size", 0) > 2_000_000:
            return {"name": meta.get("name"), "url": meta.get("webUrl"),
                    "text": f"(a {mime or 'binary'} file — open it at {meta.get('webUrl', '')})"}
        text = await self._graph("GET", f"/me/drive/items/{quote(item_id, safe='')}/content", service="OneDrive")
        return {"name": meta.get("name"), "url": meta.get("webUrl"), "text": str(text)[:20000]}


class OAuthAppCredentials:
    """An OAuth app registered once by an admin (client id [+ secret] [+ tenant]), file or environment."""

    def __init__(self, home_dir: Path, provider: str, env_client_id: str = "", env_client_secret: str = "",
                 env_tenant: str = ""):
        self._file = Path(home_dir) / f"{provider}_oauth.json"
        self._context = f"oauth:{provider}-app"
        self._env = (env_client_id.strip(), env_client_secret.strip(), env_tenant.strip())

    def get(self) -> dict | None:
        if self._env[0]:
            return {"client_id": self._env[0], "client_secret": self._env[1], "tenant": self._env[2] or "common",
                    "source": "environment"}
        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
            secret = decrypt_secret(data["client_secret_enc"], self._context) if data.get("client_secret_enc") else ""
            return {"client_id": data["client_id"], "client_secret": secret, "tenant": data.get("tenant") or "common",
                    "source": "settings"}
        except (OSError, ValueError, KeyError):
            return None

    def save(self, client_id: str, client_secret: str = "", tenant: str = "") -> None:
        if self._env[0]:
            raise ValueError("This sign-in is configured by the server's environment")
        self._file.write_text(json.dumps({
            "client_id": client_id.strip(), "tenant": (tenant or "common").strip(),
            "client_secret_enc": encrypt_secret(client_secret.strip(), self._context) if client_secret.strip() else ""}),
            encoding="utf-8")
        try:
            self._file.chmod(0o600)
        except OSError:
            pass

    def clear(self) -> None:
        if self._env[0]:
            raise ValueError("This sign-in is configured by the server's environment")
        self._file.unlink(missing_ok=True)
