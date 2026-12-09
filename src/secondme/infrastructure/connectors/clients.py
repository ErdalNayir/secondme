"""HTTPS clients for GitHub, Azure DevOps and Google (Gmail, Drive).

Each takes its credential explicitly (decrypted by the ConnectorService just for the call)
and an optional httpx transport so tests never touch the network. Errors come back as
ConnectorError with the service's own message, never with the credential.
"""

from __future__ import annotations

import base64
import re
import time
from urllib.parse import quote, urlencode, urlparse

import httpx

TIMEOUT = 30


class ConnectorError(RuntimeError):
    def __init__(self, service: str, status: int, message: str):
        super().__init__(f"{service} {status}: {message}")
        self.status = status


async def _call(service: str, client: httpx.AsyncClient, method: str, url: str, **kwargs):
    try:
        response = await client.request(method, url, **kwargs)
    except httpx.HTTPError as exc:
        raise ConnectorError(service, 0, f"cannot reach {urlparse(url).netloc}: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        try:
            body = response.json()
            message = body.get("message") or body.get("error_description") or body.get("error") or str(body)[:300]
            if isinstance(message, dict):
                message = message.get("message", str(message))
        except ValueError:
            message = response.text[:300]
        hint = {401: " (token invalid or expired)", 403: " (token lacks permission for this)", 404: " (not found, or no access)"}
        raise ConnectorError(service, response.status_code, f"{message}{hint.get(response.status_code, '')}")
    if response.status_code == 204 or not response.content:
        return {}
    return response.json() if "json" in response.headers.get("content-type", "") else response.text


def repo_path(repo: str) -> str:
    """'owner/name' only — no '..', extra slashes or query tricks in API paths."""
    repo = (repo or "").strip().removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or ".." in repo:
        raise ConnectorError("GitHub", 400, f"Use the repository as owner/name (got {repo!r})")
    return repo


def seg(value: str) -> str:
    """One URL path segment, fully escaped."""
    return quote(str(value), safe="")


def basic(user: str, secret: str) -> str:
    return "Basic " + base64.b64encode(f"{user}:{secret}".encode()).decode()


# ---------------------------------------------------------------- GitHub

class GitHubClient:
    """github.com or GitHub Enterprise (base_url https://ghe.example.com/api/v3)."""

    def __init__(self, token: str, base_url: str = "", transport: httpx.AsyncBaseTransport | None = None):
        self.api = (base_url or "https://api.github.com").rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                         "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "SecondMe"}
        self._token = token
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=TIMEOUT, headers=self._headers, transport=self._transport)

    async def _get(self, path: str, **params):
        async with self._client() as c:
            return await _call("GitHub", c, "GET", self.api + path, params=params)

    async def _send(self, method: str, path: str, body: dict):
        async with self._client() as c:
            return await _call("GitHub", c, method, self.api + path, json=body)

    # identity / git
    async def whoami(self) -> str:
        return (await self._get("/user")).get("login", "")

    @property
    def git_host(self) -> str:
        """Prefix the git auth header is restricted to (https://github.com/ or the GHE host)."""
        parsed = urlparse(self.api)
        host = "github.com" if parsed.netloc == "api.github.com" else parsed.netloc
        return f"https://{host}/"

    def git_auth_header(self) -> str:
        return "Authorization: " + basic("x-access-token", self._token)

    # repositories, issues, pull requests
    async def repos(self, limit: int = 50) -> list[dict]:
        items = await self._get("/user/repos", sort="updated", per_page=min(limit, 100))
        return [{"full_name": r["full_name"], "description": r.get("description") or "", "private": r["private"],
                 "default_branch": r.get("default_branch", "main"), "clone_url": r["clone_url"],
                 "url": r["html_url"], "updated_at": r.get("updated_at")} for r in items]

    async def issues(self, repo: str, state: str = "open", limit: int = 30) -> list[dict]:
        items = await self._get(f"/repos/{repo_path(repo)}/issues", state=state, per_page=min(limit, 100))
        return [{"number": i["number"], "title": i["title"], "state": i["state"], "url": i["html_url"],
                 "author": i["user"]["login"], "labels": [label["name"] for label in i.get("labels", [])],
                 "assignees": [a["login"] for a in i.get("assignees", [])], "body": (i.get("body") or "")[:2000]}
                for i in items if "pull_request" not in i]

    async def create_issue(self, repo: str, title: str, body: str = "", labels: list[str] | None = None) -> dict:
        i = await self._send("POST", f"/repos/{repo_path(repo)}/issues", {"title": title, "body": body, "labels": labels or []})
        return {"number": i["number"], "url": i["html_url"]}

    async def comment_issue(self, repo: str, number: int, body: str) -> dict:
        c = await self._send("POST", f"/repos/{repo_path(repo)}/issues/{int(number)}/comments", {"body": body})
        return {"url": c.get("html_url", "")}

    async def close_issue(self, repo: str, number: int) -> dict:
        i = await self._send("PATCH", f"/repos/{repo_path(repo)}/issues/{int(number)}", {"state": "closed"})
        return {"number": i["number"], "state": i["state"]}

    async def pull_requests(self, repo: str, state: str = "open", limit: int = 30) -> list[dict]:
        items = await self._get(f"/repos/{repo_path(repo)}/pulls", state=state, per_page=min(limit, 100))
        return [{"number": p["number"], "title": p["title"], "state": p["state"], "url": p["html_url"],
                 "author": p["user"]["login"], "head": p["head"]["ref"], "base": p["base"]["ref"],
                 "draft": p.get("draft", False)} for p in items]

    async def create_pull_request(self, repo: str, title: str, head: str, base: str, body: str = "") -> dict:
        p = await self._send("POST", f"/repos/{repo_path(repo)}/pulls", {"title": title, "head": head, "base": base, "body": body})
        return {"number": p["number"], "url": p["html_url"]}

    async def read_file(self, repo: str, path: str, ref: str = "") -> dict:
        clean = "/".join(seg(part) for part in path.strip("/").split("/") if part not in ("", ".", ".."))
        data = await self._get(f"/repos/{repo_path(repo)}/contents/{clean}", **({"ref": ref} if ref else {}))
        if isinstance(data, list):  # a folder
            return {"folder": path, "entries": [{"name": e["name"], "type": e["type"]} for e in data][:200]}
        text = base64.b64decode(data.get("content", "")).decode("utf-8", errors="replace") if data.get("content") else ""
        return {"path": data.get("path", path), "size": data.get("size", 0), "url": data.get("html_url", ""), "text": text[:20000]}

    async def commits(self, repo: str, limit: int = 10, branch: str = "") -> list[dict]:
        params = {"per_page": max(1, min(limit, 50)), **({"sha": branch} if branch else {})}
        return [{"sha": c["sha"][:10], "message": c["commit"]["message"].splitlines()[0][:200],
                 "author": (c["commit"].get("author") or {}).get("name", ""), "date": (c["commit"].get("author") or {}).get("date", ""),
                 "url": c.get("html_url", "")} for c in await self._get(f"/repos/{repo_path(repo)}/commits", **params)]

    async def search_code(self, query: str, limit: int = 10) -> list[dict]:
        data = await self._get("/search/code", q=query, per_page=max(1, min(limit, 30)))
        return [{"repo": i["repository"]["full_name"], "path": i["path"], "url": i["html_url"]} for i in data.get("items", [])]


# ---------------------------------------------------------------- Azure DevOps

class AzureDevOpsClient:
    """Azure DevOps Services (https://dev.azure.com/<org>) or Server (https://ado.company/<collection>)."""

    API = "7.1"
    OPEN_STATES = "('Closed', 'Done', 'Removed', 'Resolved')"

    def __init__(self, org_url: str, token: str, transport: httpx.AsyncBaseTransport | None = None):
        self.org = org_url.rstrip("/")
        self._token = token
        self._headers = {"Authorization": basic("", token), "Accept": "application/json", "User-Agent": "SecondMe"}
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=TIMEOUT, headers=self._headers, transport=self._transport)

    def _url(self, path: str, project: str = "") -> str:
        return f"{self.org}/{seg(project)}/_apis/{path}" if project else f"{self.org}/_apis/{path}"

    async def _get(self, path: str, project: str = "", **params):
        async with self._client() as c:
            return await _call("Azure DevOps", c, "GET", self._url(path, project), params={"api-version": self.API, **params})

    async def _send(self, method: str, path: str, project: str = "", json=None, content_type: str = "application/json"):
        async with self._client() as c:
            return await _call("Azure DevOps", c, method, self._url(path, project), params={"api-version": self.API},
                               json=json, headers={"Content-Type": content_type})

    @property
    def git_host(self) -> str:
        parsed = urlparse(self.org)
        return f"{parsed.scheme}://{parsed.netloc}/"

    def git_auth_header(self) -> str:
        return "Authorization: " + basic("", self._token)

    async def whoami(self) -> str:
        data = await self._get("connectionData")
        user = data.get("authenticatedUser", {})
        return user.get("providerDisplayName") or user.get("customDisplayName") or ""

    async def projects(self) -> list[dict]:
        return [{"name": p["name"], "description": p.get("description", ""), "id": p["id"]}
                for p in (await self._get("projects")).get("value", [])]

    async def repos(self, project: str) -> list[dict]:
        return [{"name": r["name"], "id": r["id"], "default_branch": (r.get("defaultBranch") or "refs/heads/main")
                 .replace("refs/heads/", ""), "clone_url": r.get("remoteUrl", ""), "url": r.get("webUrl", "")}
                for r in (await self._get("git/repositories", project)).get("value", [])]

    async def my_work_items(self, project: str = "", limit: int = 50) -> list[dict]:
        scope = f" AND [System.TeamProject] = '{project.replace(chr(39), chr(39) * 2)}'" if project else ""
        wiql = ("SELECT [System.Id] FROM WorkItems WHERE [System.AssignedTo] = @Me "
                f"AND [System.State] NOT IN {self.OPEN_STATES}{scope} ORDER BY [System.ChangedDate] DESC")
        found = await self._send("POST", "wit/wiql", json={"query": wiql})
        ids = [str(w["id"]) for w in found.get("workItems", [])[:limit]]
        return await self._items(ids)

    async def search_work_items(self, text: str, project: str = "", limit: int = 30) -> list[dict]:
        safe = text.replace("'", "''")
        scope = f" AND [System.TeamProject] = '{project.replace(chr(39), chr(39) * 2)}'" if project else ""
        wiql = ("SELECT [System.Id] FROM WorkItems WHERE ([System.Title] CONTAINS '" + safe + "' OR "
                "[System.Description] CONTAINS '" + safe + "')" + scope + " ORDER BY [System.ChangedDate] DESC")
        found = await self._send("POST", "wit/wiql", json={"query": wiql})
        return await self._items([str(w["id"]) for w in found.get("workItems", [])[:limit]])

    async def _items(self, ids: list[str]) -> list[dict]:
        if not ids:
            return []
        fields = "System.Id,System.Title,System.State,System.WorkItemType,System.TeamProject,System.IterationPath,System.AssignedTo"
        data = await self._get("wit/workitems", ids=",".join(ids), fields=fields)
        return [self._item(w) for w in data.get("value", [])]

    def _item(self, w: dict) -> dict:
        f = w.get("fields", {})
        assigned = f.get("System.AssignedTo")
        return {"id": w["id"], "title": f.get("System.Title", ""), "state": f.get("System.State", ""),
                "type": f.get("System.WorkItemType", ""), "project": f.get("System.TeamProject", ""),
                "iteration": f.get("System.IterationPath", ""),
                "assigned_to": assigned.get("displayName", "") if isinstance(assigned, dict) else (assigned or ""),
                "url": f"{self.org}/_workitems/edit/{w['id']}"}

    async def work_item(self, item_id: int) -> dict:
        w = await self._get(f"wit/workitems/{int(item_id)}")
        item = self._item(w)
        item["description"] = (w.get("fields", {}).get("System.Description") or "")[:4000]
        return item

    async def create_work_item(self, project: str, title: str, item_type: str = "Task", description: str = "") -> dict:
        ops = [{"op": "add", "path": "/fields/System.Title", "value": title}]
        if description:
            ops.append({"op": "add", "path": "/fields/System.Description", "value": description})
        w = await self._send("POST", f"wit/workitems/${seg(item_type)}", project, json=ops,
                             content_type="application/json-patch+json")
        return self._item(w)

    async def update_work_item(self, item_id: int, state: str = "", comment: str = "") -> dict:
        ops = []
        if state:
            ops.append({"op": "add", "path": "/fields/System.State", "value": state})
        if comment:
            ops.append({"op": "add", "path": "/fields/System.History", "value": comment})
        if not ops:
            return await self.work_item(item_id)
        w = await self._send("PATCH", f"wit/workitems/{int(item_id)}", json=ops, content_type="application/json-patch+json")
        return self._item(w)

    async def pull_requests(self, project: str, status: str = "active") -> list[dict]:
        data = await self._get("git/pullrequests", project, **{"searchCriteria.status": status})
        return [{"id": p["pullRequestId"], "title": p["title"], "repo": p["repository"]["name"], "status": p["status"],
                 "author": p.get("createdBy", {}).get("displayName", ""),
                 "source": p["sourceRefName"].replace("refs/heads/", ""), "target": p["targetRefName"].replace("refs/heads/", ""),
                 "url": f"{self.org}/{seg(project)}/_git/{seg(p['repository']['name'])}/pullrequest/{p['pullRequestId']}"}
                for p in data.get("value", [])]

    async def create_pull_request(self, project: str, repo: str, source: str, target: str, title: str,
                                  description: str = "") -> dict:
        p = await self._send("POST", f"git/repositories/{seg(repo)}/pullrequests", project, json={
            "sourceRefName": f"refs/heads/{source}", "targetRefName": f"refs/heads/{target}",
            "title": title, "description": description})
        return {"id": p["pullRequestId"], "url": f"{self.org}/{seg(project)}/_git/{seg(repo)}/pullrequest/{p['pullRequestId']}"}

    async def pipelines(self, project: str) -> list[dict]:
        return [{"id": p["id"], "name": p["name"], "folder": p.get("folder", "")}
                for p in (await self._get("pipelines", project)).get("value", [])]

    async def pipeline_runs(self, project: str, pipeline_id: int, limit: int = 10) -> list[dict]:
        data = await self._get(f"pipelines/{int(pipeline_id)}/runs", project)
        return [{"id": r["id"], "name": r.get("name", ""), "state": r.get("state", ""), "result": r.get("result", ""),
                 "created": r.get("createdDate", "")} for r in data.get("value", [])[:limit]]


# ---------------------------------------------------------------- Google (OAuth 2.0 + PKCE, read-only)

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_SCOPES = ("openid", "email", "https://www.googleapis.com/auth/gmail.readonly",
                 "https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.compose",
                 "https://www.googleapis.com/auth/drive.readonly",
                 "https://www.googleapis.com/auth/youtube.readonly", "https://www.googleapis.com/auth/calendar.readonly",
                 "https://www.googleapis.com/auth/calendar.events")
RECONNECT = " — reconnect Google in Connections to grant this permission"


def google_auth_url(client_id: str, redirect_uri: str, state: str, code_challenge: str) -> str:
    return GOOGLE_AUTH + "?" + urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code", "scope": " ".join(GOOGLE_SCOPES),
        "state": state, "code_challenge": code_challenge, "code_challenge_method": "S256",
        "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true"})


async def google_exchange(client_id: str, client_secret: str, code: str, redirect_uri: str, verifier: str,
                          transport: httpx.AsyncBaseTransport | None = None) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as c:
        return await _call("Google", c, "POST", GOOGLE_TOKEN, data={
            "client_id": client_id, "client_secret": client_secret, "code": code, "code_verifier": verifier,
            "grant_type": "authorization_code", "redirect_uri": redirect_uri})


class GoogleClient:
    def __init__(self, client_id: str, client_secret: str, refresh_token: str,
                 transport: httpx.AsyncBaseTransport | None = None):
        self._creds = (client_id, client_secret, refresh_token)
        self._transport = transport
        self._access = ("", 0.0)

    async def _token(self) -> str:
        token, expires = self._access
        if token and time.time() < expires - 60:
            return token
        client_id, client_secret, refresh = self._creds
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=self._transport) as c:
            data = await _call("Google", c, "POST", GOOGLE_TOKEN, data={
                "client_id": client_id, "client_secret": client_secret, "refresh_token": refresh,
                "grant_type": "refresh_token"})
        self._access = (data["access_token"], time.time() + int(data.get("expires_in", 3600)))
        return data["access_token"]

    async def _get(self, url: str, **params):
        headers = {"Authorization": f"Bearer {await self._token()}"}
        async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers, transport=self._transport) as c:
            return await _call("Google", c, "GET", url, params=params)

    async def _post(self, url: str, body: dict):
        headers = {"Authorization": f"Bearer {await self._token()}"}
        async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers, transport=self._transport) as c:
            return await _call("Google", c, "POST", url, json=body)

    async def whoami(self) -> str:
        return (await self._get("https://openidconnect.googleapis.com/v1/userinfo")).get("email", "")

    async def gmail_recent(self, limit: int = 10, unread_only: bool = False) -> list[dict]:
        return await self.gmail_search("in:inbox" + (" is:unread" if unread_only else ""), limit)

    async def gmail_reply(self, message_id: str, body: str) -> dict:
        """Reply in the same thread (to the sender)."""
        from email.message import EmailMessage

        base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
        original = await self._get(f"{base}/{seg(message_id)}", format="metadata",
                                   metadataHeaders=["From", "Reply-To", "Subject", "Message-ID", "References"])
        headers = {h["name"].lower(): h["value"] for h in original.get("payload", {}).get("headers", [])}
        message = EmailMessage()
        message["To"] = headers.get("reply-to") or headers.get("from", "")
        subject = headers.get("subject", "")
        message["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        if headers.get("message-id"):
            message["In-Reply-To"] = headers["message-id"]
            message["References"] = (headers.get("references", "") + " " + headers["message-id"]).strip()
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip("=")
        try:
            sent = await self._post(f"{base}/send", {"raw": raw, "threadId": original.get("threadId", "")})
        except ConnectorError as exc:
            raise ConnectorError("Gmail", exc.status, str(exc) + (RECONNECT if exc.status == 403 else "")) from exc
        return {"id": sent.get("id", ""), "to": message["To"], "subject": message["Subject"]}

    async def gmail_draft(self, to: str, subject: str, body: str, cc: str = "") -> dict:
        """Save a draft (not sent) — needs the gmail.compose permission."""
        from email.message import EmailMessage

        message = EmailMessage()
        message["To"], message["Subject"] = to, subject
        if cc:
            message["Cc"] = cc
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip("=")
        try:
            draft = await self._post("https://gmail.googleapis.com/gmail/v1/users/me/drafts", {"message": {"raw": raw}})
        except ConnectorError as exc:
            raise ConnectorError("Gmail", exc.status, str(exc) + (RECONNECT if exc.status == 403 else "")) from exc
        return {"id": draft.get("id", ""), "note": "Saved in Gmail > Drafts (not sent)"}

    async def gmail_send(self, to: str, subject: str, body: str, cc: str = "") -> dict:
        """Send a plain-text email from the connected account (needs the gmail.send permission)."""
        from email.message import EmailMessage

        message = EmailMessage()
        message["To"], message["Subject"] = to, subject
        if cc:
            message["Cc"] = cc
        message.set_content(body)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip("=")
        try:
            sent = await self._post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", {"raw": raw})
        except ConnectorError as exc:
            raise ConnectorError("Gmail", exc.status, str(exc) + (RECONNECT if exc.status == 403 else "")) from exc
        return {"id": sent.get("id", ""), "to": to, "subject": subject}

    async def calendar_events(self, days: int = 7, query: str = "") -> list[dict]:
        """Events of the primary calendar from now to `days` ahead."""
        from datetime import UTC, datetime, timedelta

        now = datetime.now(UTC)
        params = {"timeMin": now.isoformat(), "timeMax": (now + timedelta(days=max(1, min(days, 90)))).isoformat(),
                  "singleEvents": "true", "orderBy": "startTime", "maxResults": 50}
        if query:
            params["q"] = query
        try:
            data = await self._get("https://www.googleapis.com/calendar/v3/calendars/primary/events", **params)
        except ConnectorError as exc:
            raise ConnectorError("Calendar", exc.status, str(exc) + (RECONNECT if exc.status == 403 else "")) from exc
        return [{"summary": e.get("summary", "(no title)"), "start": (e.get("start") or {}).get("dateTime") or
                 (e.get("start") or {}).get("date", ""), "end": (e.get("end") or {}).get("dateTime") or
                 (e.get("end") or {}).get("date", ""), "location": e.get("location", ""),
                 "attendees": [a.get("email", "") for a in e.get("attendees", [])][:20], "url": e.get("htmlLink", "")}
                for e in data.get("items", [])]

    async def calendar_create_event(self, summary: str, start: str, end: str, description: str = "",
                                    attendees: list[str] | None = None, timezone: str = "Europe/Istanbul") -> dict:
        body = {"summary": summary, "description": description,
                "start": {"dateTime": start, "timeZone": timezone}, "end": {"dateTime": end, "timeZone": timezone},
                "attendees": [{"email": a} for a in (attendees or []) if "@" in a]}
        try:
            event = await self._post("https://www.googleapis.com/calendar/v3/calendars/primary/events", body)
        except ConnectorError as exc:
            raise ConnectorError("Calendar", exc.status, str(exc) + (RECONNECT if exc.status == 403 else "")) from exc
        return {"id": event.get("id", ""), "url": event.get("htmlLink", ""), "summary": summary}

    async def _yt(self, resource: str, **params) -> dict:
        return await self._get(f"https://www.googleapis.com/youtube/v3/{resource}", **params)

    async def youtube_channel_latest(self, channel: str, limit: int = 5) -> dict:
        """Newest uploads of a channel, found by @handle or name (search 100 units + 2 cheap reads)."""
        name = channel.strip().removeprefix("https://www.youtube.com/").strip("/")
        if name.startswith("@"):
            found = await self._yt("channels", part="snippet,contentDetails", forHandle=name)
        else:
            hits = await self._yt("search", part="snippet", type="channel", q=name, maxResults=1)
            ids = [i["id"]["channelId"] for i in hits.get("items", []) if i.get("id", {}).get("channelId")]
            if not ids:
                raise ConnectorError("YouTube", 404, f"no channel matches {channel!r}")
            found = await self._yt("channels", part="snippet,contentDetails", id=ids[0])
        if not found.get("items"):
            raise ConnectorError("YouTube", 404, f"no channel matches {channel!r}")
        info = found["items"][0]
        uploads = info["contentDetails"]["relatedPlaylists"]["uploads"]
        items = await self._yt("playlistItems", part="snippet,contentDetails", playlistId=uploads,
                               maxResults=max(1, min(limit, 20)))
        from html import unescape

        videos = [{"title": unescape(i["snippet"].get("title", "")), "published": i["contentDetails"].get("videoPublishedAt", ""),
                   "video_id": i["contentDetails"]["videoId"],
                   "url": f"https://www.youtube.com/watch?v={i['contentDetails']['videoId']}"} for i in items.get("items", [])]
        videos.sort(key=lambda v: v["published"], reverse=True)
        return {"channel": unescape(info["snippet"].get("title", "")), "handle": info["snippet"].get("customUrl", ""),
                "videos": videos}

    async def youtube_search(self, query: str, limit: int = 5) -> list[dict]:
        """Find YouTube videos (needs the youtube.readonly permission)."""
        try:
            data = await self._get("https://www.googleapis.com/youtube/v3/search", part="snippet", type="video",
                                   videoEmbeddable="true", q=query, maxResults=max(1, min(limit, 15)))
        except ConnectorError as exc:
            raise ConnectorError("YouTube", exc.status, str(exc) + (RECONNECT if exc.status == 403 else "")) from exc
        return youtube_items(data)

    async def gmail_search(self, query: str, limit: int = 10) -> list[dict]:
        base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
        found = await self._get(base, q=query, maxResults=min(limit, 25))
        results = []
        for m in found.get("messages", []):
            msg = await self._get(f"{base}/{m['id']}", format="metadata", metadataHeaders=["From", "Subject", "Date"])
            headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
            results.append({"id": m["id"], "from": headers.get("From", ""), "subject": headers.get("Subject", ""),
                            "date": headers.get("Date", ""), "snippet": msg.get("snippet", "")})
        return results

    async def gmail_read(self, message_id: str) -> dict:
        msg = await self._get(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{seg(message_id)}", format="full")
        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
        return {"id": message_id, "from": headers.get("From", ""), "to": headers.get("To", ""),
                "subject": headers.get("Subject", ""), "date": headers.get("Date", ""),
                "body": _gmail_text(msg.get("payload", {}))[:12000]}

    async def drive_search(self, query: str, limit: int = 10) -> list[dict]:
        safe = query.replace("\\", "\\\\").replace("'", "\\'")
        data = await self._get("https://www.googleapis.com/drive/v3/files", pageSize=min(limit, 50),
                               q=f"(name contains '{safe}' or fullText contains '{safe}') and trashed = false",
                               fields="files(id,name,mimeType,modifiedTime,webViewLink)", orderBy="modifiedTime desc")
        return [{"id": f["id"], "name": f["name"], "type": f["mimeType"], "modified": f.get("modifiedTime", ""),
                 "url": f.get("webViewLink", "")} for f in data.get("files", [])]

    async def drive_read(self, file_id: str) -> dict:
        meta = await self._get(f"https://www.googleapis.com/drive/v3/files/{seg(file_id)}", fields="id,name,mimeType,webViewLink")
        mime = meta.get("mimeType", "")
        exports = {"application/vnd.google-apps.document": "text/plain",
                   "application/vnd.google-apps.spreadsheet": "text/csv",
                   "application/vnd.google-apps.presentation": "text/plain"}
        if mime in exports:
            text = await self._get(f"https://www.googleapis.com/drive/v3/files/{seg(file_id)}/export", mimeType=exports[mime])
        elif mime.startswith("text/") or mime in ("application/json", "application/xml"):
            text = await self._get(f"https://www.googleapis.com/drive/v3/files/{seg(file_id)}", alt="media")
        else:
            text = f"(binary file of type {mime} — open it at {meta.get('webViewLink', '')})"
        return {"id": file_id, "name": meta.get("name", ""), "type": mime, "url": meta.get("webViewLink", ""),
                "text": (text if isinstance(text, str) else str(text))[:20000]}


def _gmail_text(part: dict) -> str:
    if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(part["body"]["data"] + "==").decode("utf-8", errors="replace")
    texts = [_gmail_text(p) for p in part.get("parts", [])]
    return "\n".join(t for t in texts if t)



# ---------------------------------------------------------------- public Google APIs (API key)

def youtube_items(data: dict) -> list[dict]:
    from html import unescape  # YouTube returns HTML-escaped titles ("AI&#39;s")

    return [{"title": unescape(i["snippet"].get("title", "")), "channel": unescape(i["snippet"].get("channelTitle", "")),
             "published": i["snippet"].get("publishedAt", ""), "video_id": i["id"]["videoId"],
             "url": f"https://www.youtube.com/watch?v={i['id']['videoId']}"}
            for i in data.get("items", []) if i.get("id", {}).get("videoId")]


class GoogleApiClient:
    """YouTube Data, Places (New) and Weather with API keys — public data, no sign-in."""

    def __init__(self, api_key: str, maps_key: str = "", transport: httpx.AsyncBaseTransport | None = None):
        self._key = api_key
        self._maps_key = maps_key or api_key
        self._transport = transport

    def _client(self, **headers) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=TIMEOUT, headers=headers, transport=self._transport)

    async def youtube_search(self, query: str, limit: int = 5) -> list[dict]:
        if not self._key:
            raise ConnectorError("YouTube", 0, "add a Google API key in Settings > Google APIs")
        async with self._client() as c:
            data = await _call("YouTube", c, "GET", "https://www.googleapis.com/youtube/v3/search",
                               params={"part": "snippet", "type": "video", "videoEmbeddable": "true", "q": query,
                                       "maxResults": max(1, min(limit, 15)), "key": self._key})
        return youtube_items(data)

    # Field masks decide the price: rating/phone/website/hours are Enterprise fields (1,000 free calls a month),
    # name/address/location are Pro (5,000 free). Weather only needs the location.
    FULL_MASK = ("places.displayName,places.formattedAddress,places.location,places.rating,places.userRatingCount,"
                 "places.googleMapsUri,places.currentOpeningHours.openNow,places.nationalPhoneNumber,places.websiteUri")
    LOCATION_MASK = "places.displayName,places.formattedAddress,places.location"

    async def _yt(self, resource: str, **params) -> dict:
        if not self._key:
            raise ConnectorError("YouTube", 0, "add a Google API key in Settings > Google APIs")
        async with self._client() as c:
            return await _call("YouTube", c, "GET", f"https://www.googleapis.com/youtube/v3/{resource}",
                               params={**params, "key": self._key})

    async def youtube_channel_latest(self, channel: str, limit: int = 5) -> dict:
        """Newest uploads of a channel, found by @handle or name (search 100 units + 2 cheap reads)."""
        name = channel.strip().removeprefix("https://www.youtube.com/").strip("/")
        if name.startswith("@"):
            found = await self._yt("channels", part="snippet,contentDetails", forHandle=name)
        else:
            hits = await self._yt("search", part="snippet", type="channel", q=name, maxResults=1)
            ids = [i["id"]["channelId"] for i in hits.get("items", []) if i.get("id", {}).get("channelId")]
            if not ids:
                raise ConnectorError("YouTube", 404, f"no channel matches {channel!r}")
            found = await self._yt("channels", part="snippet,contentDetails", id=ids[0])
        if not found.get("items"):
            raise ConnectorError("YouTube", 404, f"no channel matches {channel!r}")
        info = found["items"][0]
        uploads = info["contentDetails"]["relatedPlaylists"]["uploads"]
        items = await self._yt("playlistItems", part="snippet,contentDetails", playlistId=uploads,
                               maxResults=max(1, min(limit, 20)))
        from html import unescape

        videos = [{"title": unescape(i["snippet"].get("title", "")), "published": i["contentDetails"].get("videoPublishedAt", ""),
                   "video_id": i["contentDetails"]["videoId"],
                   "url": f"https://www.youtube.com/watch?v={i['contentDetails']['videoId']}"} for i in items.get("items", [])]
        videos.sort(key=lambda v: v["published"], reverse=True)
        return {"channel": unescape(info["snippet"].get("title", "")), "handle": info["snippet"].get("customUrl", ""),
                "videos": videos}

    async def places_search(self, query: str, limit: int = 5, mask: str = FULL_MASK) -> list[dict]:
        if not self._maps_key:
            raise ConnectorError("Places", 0, "add a Google Maps API key in Settings > Google APIs")
        async with self._client(**{"X-Goog-Api-Key": self._maps_key, "X-Goog-FieldMask": mask}) as c:
            data = await _call("Places", c, "POST", "https://places.googleapis.com/v1/places:searchText",
                               json={"textQuery": query, "maxResultCount": max(1, min(limit, 20))})
        return [{"name": (p.get("displayName") or {}).get("text", ""), "address": p.get("formattedAddress", ""),
                 "rating": p.get("rating"), "ratings": p.get("userRatingCount"), "phone": p.get("nationalPhoneNumber", ""),
                 "website": p.get("websiteUri", ""), "open_now": (p.get("currentOpeningHours") or {}).get("openNow"),
                 "maps_url": p.get("googleMapsUri", ""), "lat": (p.get("location") or {}).get("latitude"),
                 "lng": (p.get("location") or {}).get("longitude")} for p in data.get("places", [])]

    async def weather(self, place: str, days: int = 0) -> dict:
        """Current conditions (days=0) or a daily forecast (1-10 days) for a place name."""
        found = await self.places_search(place, 1, self.LOCATION_MASK)  # cheaper SKU: location only
        if not found:
            raise ConnectorError("Weather", 404, f"couldn't find {place!r}")
        spot = found[0]
        params = {"key": self._maps_key, "location.latitude": spot["lat"], "location.longitude": spot["lng"]}
        async with self._client() as c:
            if days <= 0:
                now = await _call("Weather", c, "GET", "https://weather.googleapis.com/v1/currentConditions:lookup",
                                  params=params)
                return {"place": spot["address"] or spot["name"],
                        "condition": ((now.get("weatherCondition") or {}).get("description") or {}).get("text", ""),
                        "temperature_c": (now.get("temperature") or {}).get("degrees"),
                        "feels_like_c": (now.get("feelsLikeTemperature") or {}).get("degrees"),
                        "humidity_pct": now.get("relativeHumidity"),
                        "wind_kmh": ((now.get("wind") or {}).get("speed") or {}).get("value"),
                        "rain_chance_pct": (((now.get("precipitation") or {}).get("probability")) or {}).get("percent")}
            data = await _call("Weather", c, "GET", "https://weather.googleapis.com/v1/forecast/days:lookup",
                               params={**params, "days": max(1, min(days, 10))})
        out = []
        for d in data.get("forecastDays", []):
            date = d.get("displayDate") or {}
            day = d.get("daytimeForecast") or {}
            out.append({"date": f"{date.get('year')}-{date.get('month', 0):02d}-{date.get('day', 0):02d}",
                        "condition": ((day.get("weatherCondition") or {}).get("description") or {}).get("text", ""),
                        "max_c": (d.get("maxTemperature") or {}).get("degrees"),
                        "min_c": (d.get("minTemperature") or {}).get("degrees"),
                        "rain_chance_pct": ((day.get("precipitation") or {}).get("probability") or {}).get("percent")})
        return {"place": spot["address"] or spot["name"], "days": out}


async def youtube_video_exists(video_id: str, transport: httpx.AsyncBaseTransport | None = None) -> bool:
    """Is this a real, public YouTube video? (oEmbed: no key, no quota). Unknown on network errors -> True."""
    try:
        async with httpx.AsyncClient(timeout=8, transport=transport) as c:
            r = await c.get("https://www.youtube.com/oembed",
                            params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"})
        return r.status_code != 404 and r.status_code != 400
    except httpx.HTTPError:
        return True


async def url_alive(url: str, hooks: dict | None = None) -> bool:
    """False only when a link certainly doesn't exist (404 / 410 / unknown host); anything else counts as alive."""
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True, event_hooks=hooks or {},
                                     headers={"User-Agent": "Mozilla/5.0 SecondMe link check"}) as c:
            r = await c.head(url)
            if r.status_code in (405, 403, 400):
                r = await c.get(url)
        return r.status_code not in (404, 410)
    except httpx.ConnectError as exc:
        text = str(exc).lower()
        return not ("getaddrinfo" in text or "name or service not known" in text or "nodename" in text or "11001" in text)
    except Exception:
        return True
