"""ConnectorService — secure connections to GitHub, Azure DevOps and Google, plus git.

Rules enforced here (not in the UI):
  * personal connections: only their creator sees or uses them;
    workspace connections: owners create/change them, editors use them, viewers can't.
  * secrets are AES-GCM encrypted bound to the connection id; the API never returns them.
  * on a shared server, custom base URLs (GitHub Enterprise / Azure DevOps Server) must be
    on CONNECTOR_ALLOWED_HOSTS; plain http is refused.
  * Google uses OAuth 2.0 + PKCE; the state is random, single-use, hashed at rest, 10 minutes.
  * git runs where the folder is: this process (desktop) or the user's runner (server). A
    shared (workspace) token is only ever sent to a workspace OWNER's runner.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import secrets
from datetime import timedelta
from urllib.parse import urlparse
from uuid import uuid4

from corewishlib.exceptions import AuthorizationException, BusinessException, NotFoundException
from corewishlib.utils import utc_now_naive

from secondme.application.activity.log import ActivityLog
from secondme.application.common.scope import current_scope
from secondme.application.common.views import to_view
from secondme.domain.entities import Connection
from secondme.domain.entities.connection import KINDS, SCOPE_PERSONAL, SCOPE_WORKSPACE
from secondme.domain.repositories import ConnectionRepository

OAUTH_TTL = timedelta(minutes=10)
DEFAULT_HOSTS = {"github": "https://api.github.com", "azure_devops": "https://dev.azure.com"}


class ConnectorService:
    def __init__(self, connections: ConnectionRepository, activity: ActivityLog, factory, crypto, *,
                 is_server: bool, allowed_hosts: list[str]):
        self._connections = connections
        self._activity = activity
        self.factory = factory  # builds service clients and the GitRunner (tests swap transports)
        self._crypto = crypto  # encrypt(plaintext, context) / decrypt(token, context)
        self._is_server = is_server
        self._allowed_hosts = [h.strip().lower() for h in allowed_hosts if h.strip()]
        self.git_dispatch = None  # set by the container: send a git task to a runner and wait
        self.audit = None  # AuditLog (set by the container)
        self.google_app = None  # IGoogleAppCredentials: SecondMe's own Google client (one-click sign-in)
        self.microsoft_app = None  # the same for Microsoft 365 (Outlook, Calendar, OneDrive)
        self.jobs = None  # JobService: actions that wait for the person's approval
        self.settings_store = None  # ISettingsStore: the workspace's Google API keys
        self.watches = None  # WatchService: "tell me when ..." alarms
        self.notifier = None  # Notifier (set by the container)

    # -- visibility -----------------------------------------------------------------

    def _can_see(self, connection: Connection) -> bool:
        scope = current_scope()
        return connection.scope == SCOPE_WORKSPACE or connection.created_by == scope.user_id

    def _can_manage(self, connection: Connection) -> bool:
        scope = current_scope()
        return connection.created_by == scope.user_id if connection.scope == SCOPE_PERSONAL else scope.is_owner

    async def visible(self, kind: str | None = None) -> list[Connection]:
        return [c for c in await self._connections.list_all() if self._can_see(c) and (not kind or c.kind == kind)]

    async def get(self, connection_id: str) -> Connection:
        connection = await self._connections.get_by_id(connection_id)
        if connection is None or not self._can_see(connection):
            raise NotFoundException("Connection not found")
        return connection

    async def pick(self, kind: str, name: str = "") -> Connection:
        """The connection a tool should use: by name, else the user's personal one, else a shared one."""
        options = [c for c in await self.visible(kind) if c.status == "active"]
        if name:
            options = [c for c in options if c.name.lower() == name.lower() or c.id == name]
        if not options:
            label = {"github": "GitHub", "azure_devops": "Azure DevOps", "google": "Google",
                     "microsoft": "Microsoft 365"}[kind]
            raise BusinessException(f"No active {label} connection — add one in Connections")
        mine = [c for c in options if c.scope == SCOPE_PERSONAL]
        return (mine or options)[0]

    # -- create / change ------------------------------------------------------------------

    def _check_url(self, url: str) -> str:
        url = (url or "").strip().rstrip("/")
        parsed = urlparse(url)
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            raise BusinessException("Enter a full https:// URL")
        if self._is_server:
            if parsed.scheme != "https":
                raise BusinessException("Only https URLs are allowed on a shared server")
            host = parsed.hostname.lower()
            if not any(host == h or (h.startswith("*.") and host.endswith(h[1:])) for h in self._allowed_hosts):
                raise BusinessException(f"{host} is not on the server's CONNECTOR_ALLOWED_HOSTS list — ask the admin")
        return url

    async def create(self, kind: str, name: str, scope: str, config: dict, token: str) -> Connection:
        if kind not in ("github", "azure_devops"):
            raise BusinessException("Use the Google sign-in flow for Google")
        if not current_scope().can_write:
            raise AuthorizationException("Viewers can't add connections")
        if scope == SCOPE_WORKSPACE and not current_scope().is_owner:
            raise AuthorizationException("Only workspace owners can add shared connections")
        if not token.strip():
            raise BusinessException("A personal access token is required")
        if kind == "github":
            config = {"base_url": self._check_url(config.get("base_url") or DEFAULT_HOSTS["github"])}
        else:
            org = self._check_url(config.get("org_url") or "")
            if urlparse(org).hostname == "dev.azure.com" and len([p for p in urlparse(org).path.split("/") if p]) != 1:
                raise BusinessException("Use your organization URL, e.g. https://dev.azure.com/my-org")
            config = {"org_url": org, "default_project": (config.get("default_project") or "").strip()}
        connection = Connection(id=str(uuid4()), kind=kind, name=(name or kind).strip()[:120],
                                scope=scope if scope in (SCOPE_PERSONAL, SCOPE_WORKSPACE) else SCOPE_PERSONAL,
                                config=config)
        connection.secret_enc = self._crypto.encrypt(token.strip(), connection.id)
        await self._connections.add(connection)
        await self.test(connection.id)
        await self._activity.record("connection_added", f"{kind}: {connection.name}", connection_id=connection.id)
        await self._audited("connection_added", f"{kind}: {connection.name}", scope=connection.scope,
                            url=config.get("base_url") or config.get("org_url"))
        return await self.get(connection.id)

    async def update(self, connection_id: str, name: str | None, token: str | None, config: dict | None) -> Connection:
        connection = await self.get(connection_id)
        if not self._can_manage(connection):
            raise AuthorizationException("You can't change this connection")
        if name:
            connection.name = name.strip()[:120]
        if config and connection.kind == "azure_devops" and "default_project" in config:
            connection.config = {**connection.config, "default_project": str(config["default_project"]).strip()}
        if token:
            connection.secret_enc = self._crypto.encrypt(token.strip(), connection.id)
        await self._connections.update(connection)
        await self._audited("connection_updated", f"{connection.kind}: {connection.name}", token_replaced=bool(token))
        if token:
            await self.test(connection.id)
        return await self.get(connection.id)

    async def delete(self, connection_id: str) -> None:
        connection = await self.get(connection_id)
        if not self._can_manage(connection):
            raise AuthorizationException("You can't remove this connection")
        await self._connections.delete(connection.id)
        await self._activity.record("connection_removed", f"{connection.kind}: {connection.name}")
        await self._audited("connection_removed", f"{connection.kind}: {connection.name}", scope=connection.scope)
        if connection.scope == SCOPE_WORKSPACE and self.notifier:
            scope = current_scope()
            await self.notifier.notify_owners(scope.workspace_id, "warning", "A shared connection was removed",
                                              f"{scope.email}: {connection.kind} · {connection.name}", "#/connections",
                                              exclude_user=scope.user_id)

    async def test(self, connection_id: str) -> Connection:
        connection = await self.get(connection_id)
        was = connection.status
        try:
            connection.account = (await self.client(connection).whoami())[:300]
            connection.status, connection.status_detail = "active", ""
        except Exception as exc:
            connection.status, connection.status_detail = "error", str(exc)[:500]
        connection.last_checked_at = utc_now_naive()
        await self._connections.update(connection)
        if was == "active" and connection.status == "error" and self.notifier:
            await self.notifier.notify(connection.created_by, "warning", f"Connection '{connection.name}' stopped working",
                                       connection.status_detail, "#/connections", connection.workspace_id, dedupe_minutes=60)
        return connection

    async def connected_kinds(self) -> set[str]:
        """Which services this person can use right now (agents only get tools for these).
        Besides connections: "youtube" (Google sign-in or API key) and "google_maps" (Places + Weather)."""
        kinds = {c.kind for c in await self.visible() if c.status == "active"}
        keys = self._google_keys()
        if "google" in kinds or keys[0]:
            kinds.add("youtube")
        if keys[1] or keys[0]:
            kinds.add("google_maps")
        return kinds

    def _google_keys(self) -> tuple[str, str]:
        if self.settings_store is None:
            return "", ""
        settings = self.settings_store.get()
        return settings.get("google_api_key", ""), settings.get("google_maps_api_key", "")

    def google_api(self):
        """Client for public Google APIs (YouTube, Places, Weather) with the workspace's API keys."""
        key, maps_key = self._google_keys()
        if not (key or maps_key):
            raise BusinessException("Add a Google API key in Settings > Google APIs")
        return self.factory.google_api(key, maps_key)

    async def request_approval(self, kind: str, title: str, payload: dict) -> object:
        """Prepare an action (send an email...) that runs only after the person approves it."""
        if self.jobs is None:
            raise BusinessException("Approvals aren't available")
        job = await self.jobs.create(kind, title, payload, hold=True)
        scope = current_scope()
        if self.notifier:
            await self.notifier.notify(scope.user_id, "warning", f"Approval needed: {title}",
                                       "An agent prepared this. Open the chat to send or discard it.", "#/brain",
                                       scope.workspace_id)
        return job

    # -- clients ----------------------------------------------------------------------

    def _secret(self, connection: Connection) -> str:
        return self._crypto.decrypt(connection.secret_enc, connection.id) if connection.secret_enc else ""

    def client(self, connection: Connection):
        secret = self._secret(connection)
        if connection.kind == "github":
            return self.factory.github(secret, connection.config.get("base_url", ""))
        if connection.kind == "azure_devops":
            return self.factory.azure_devops(connection.config["org_url"], secret)
        data = json.loads(secret or "{}")
        if connection.kind == "microsoft":
            async def keep_rotated_token(refresh_token: str) -> None:  # Microsoft rotates refresh tokens
                connection.secret_enc = self._crypto.encrypt(json.dumps({**data, "refresh_token": refresh_token}),
                                                             connection.id)
                await self._connections.save_unscoped(connection)

            return self.factory.microsoft(connection.config["client_id"], data.get("client_secret", ""),
                                          connection.config.get("tenant", "common"), data.get("refresh_token", ""),
                                          keep_rotated_token)
        return self.factory.google(connection.config["client_id"], data.get("client_secret", ""), data.get("refresh_token", ""))

    async def use(self, kind: str, name: str = ""):
        if not current_scope().can_write:
            raise AuthorizationException("Viewers can't use connections")
        return self.client(await self.pick(kind, name))

    # -- OAuth sign-in (authorization code + PKCE): Google, Microsoft ------------------------------

    async def google_start(self, name: str, scope: str, client_id: str, client_secret: str, redirect_uri: str) -> str:
        return await self.oauth_start("google", name, scope, redirect_uri, client_id, client_secret)

    async def microsoft_start(self, name: str, scope: str, redirect_uri: str) -> str:
        return await self.oauth_start("microsoft", name, scope, redirect_uri)

    async def oauth_start(self, provider: str, name: str, scope: str, redirect_uri: str, client_id: str = "",
                          client_secret: str = "") -> str:
        if not current_scope().can_write:
            raise AuthorizationException("Viewers can't add connections")
        if scope == SCOPE_WORKSPACE and not current_scope().is_owner:
            raise AuthorizationException("Only workspace owners can add shared connections")
        label = {"google": "Google", "microsoft": "Microsoft"}[provider]
        tenant = "common"
        if not client_id.strip():  # one-click: SecondMe's own app, set up once by an admin
            apps = {"google": self.google_app, "microsoft": self.microsoft_app}
            app = apps[provider].get() if apps[provider] else None
            if app is None:
                raise BusinessException(f"{label} sign-in isn't set up yet — an admin does it once on the Connections page")
            client_id, client_secret, tenant = app["client_id"], app.get("client_secret", ""), app.get("tenant", "common")
        if not client_id.strip() or (provider == "google" and not client_secret.strip()):
            raise BusinessException(f"{label} OAuth client ID and secret are required")
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        connection = Connection(id=str(uuid4()), kind=provider, name=(name or label).strip()[:120],
                                scope=scope if scope in (SCOPE_PERSONAL, SCOPE_WORKSPACE) else SCOPE_PERSONAL,
                                config={"client_id": client_id.strip(), "redirect_uri": redirect_uri, "tenant": tenant},
                                status="pending", oauth_state_hash=_hash(state))
        connection.secret_enc = self._crypto.encrypt(json.dumps({"client_secret": client_secret.strip(),
                                                                 "verifier": verifier}), connection.id)
        await self._connections.add(connection)
        if provider == "microsoft":
            return self.factory.microsoft_auth_url(client_id.strip(), tenant, redirect_uri, state, challenge)
        return self.factory.google_auth_url(client_id.strip(), redirect_uri, state, challenge)

    async def google_callback(self, state: str, code: str) -> Connection:
        return await self.oauth_callback(state, code)

    async def oauth_callback(self, state: str, code: str) -> Connection:
        """Runs WITHOUT a session (cross-site redirect from Google / Microsoft): the state is the proof."""
        connection = await self._connections.get_by_state_hash(_hash(state or ""))
        if connection is None or connection.status != "pending":
            raise BusinessException("This sign-in link is invalid or was already used — start again")
        connection.oauth_state_hash = ""  # single use, even if the rest fails
        if utc_now_naive() - connection.created_at > OAUTH_TTL:
            connection.status, connection.status_detail = "error", "Sign-in took too long — start again"
            await self._connections.save_unscoped(connection)
            raise BusinessException(connection.status_detail)
        label = {"google": "Google", "microsoft": "Microsoft"}.get(connection.kind, connection.kind)
        pending = json.loads(self._crypto.decrypt(connection.secret_enc, connection.id))
        config = connection.config
        try:
            if connection.kind == "microsoft":
                tokens = await self.factory.microsoft_exchange(config["client_id"], pending["client_secret"],
                                                               config.get("tenant", "common"), code,
                                                               config["redirect_uri"], pending["verifier"])
            else:
                tokens = await self.factory.google_exchange(config["client_id"], pending["client_secret"], code,
                                                            config["redirect_uri"], pending["verifier"])
            if not tokens.get("refresh_token"):
                raise BusinessException(f"{label} returned no refresh token — remove SecondMe's access in your "
                                        f"{label} account and connect again")
            connection.secret_enc = self._crypto.encrypt(json.dumps({"client_secret": pending["client_secret"],
                                                                     "refresh_token": tokens["refresh_token"]}),
                                                         connection.id)
            connection.status, connection.status_detail = "active", ""
            connection.account = (await self.client(connection).whoami())[:300]
        except Exception as exc:
            connection.status, connection.status_detail = "error", str(exc)[:500]
        connection.last_checked_at = utc_now_naive()
        await self._connections.save_unscoped(connection)
        ok = connection.status == "active"
        if self.audit:
            await self.audit.record(f"{connection.kind}_connected" if ok else f"{connection.kind}_connect_failed",
                                    connection.account or connection.name, "ok" if ok else "failed",
                                    workspace_id=connection.workspace_id, actor_id=connection.created_by)
        if self.notifier:
            await self.notifier.notify(connection.created_by, "success" if ok else "error",
                                       f"{label} connected: {connection.account}" if ok else f"{label} sign-in failed",
                                       "" if ok else connection.status_detail, "#/connections", connection.workspace_id)
        return connection

    # -- git -------------------------------------------------------------------------------

    async def git_auth_for(self, url: str) -> tuple[dict | None, Connection | None]:
        """Match a remote URL to a visible connection by host; returns the scoped auth header."""
        from secondme.infrastructure.connectors.git import host_of  # pure helper

        host = host_of(url)
        if not host:
            return None, None
        for connection in [c for c in await self.visible() if c.status == "active" and c.kind != "google"]:
            client = self.client(connection)
            if client.git_host.lower() == host.lower():
                return {"host": client.git_host, "header": client.git_auth_header()}, connection
        return None, None

    async def git(self, op: str, folder: str, *, url: str = "", branch: str = "", message: str = "",
                  name: str = "", runner_id: str = "", allow_protected: bool = False) -> dict:
        """Run one git operation where the folder lives. Returns {"ok": bool, ...} (errors as "error")."""
        scope = current_scope()
        if not scope.can_write:
            raise AuthorizationException("Viewers can't run git operations")
        if op not in GIT_OPS:
            raise BusinessException(f"Unknown git operation {op!r}")
        if not folder.strip():
            raise BusinessException("A folder is required")
        identity = {"name": scope.email.split("@")[0], "email": scope.email} if scope.email else None
        task = {"op": op, "folder": folder, "url": url, "branch": branch, "message": message, "name": name,
                "identity": identity, "allow_protected": allow_protected}
        if runner_id or self._is_server:
            if not runner_id or self.git_dispatch is None:
                raise BusinessException("On a shared server, git runs on your computer: choose one of your runners")
            # the runner asks for the credential itself (runner_git_auth) — it is never stored in the job
            result = await self.git_dispatch(task, runner_id)
        else:
            runner = self.factory.git()
            auth = None
            if op in ("clone", "pull", "push"):
                remote = url if op == "clone" else await asyncio.to_thread(runner.remote_url, folder)
                auth = (await self.git_auth_for(remote))[0]
            result = await asyncio.to_thread(run_git_op, runner, {**task, "auth": auth})
        if op in ("clone", "commit", "push", "branch", "pull"):
            if result.get("ok") and op != "pull":
                await self._activity.record(f"git_{op}", result.get("folder") or folder, url=url,
                                            branch=result.get("branch", branch), runner_id=runner_id)
            await self._audited(f"git_{op}", result.get("folder") or folder, "ok" if result.get("ok") else "failed",
                                url=url, branch=result.get("branch", branch), runner_id=runner_id,
                                protected_push=allow_protected, error=result.get("error", ""))
        if op == "push" and result.get("ok") and allow_protected and self.notifier:
            await self.notifier.notify_owners(scope.workspace_id, "warning",
                                              f"Direct push to protected branch '{result.get('branch')}'",
                                              f"{scope.email} · {folder}", "#/work", exclude_user=scope.user_id)
        return result

    async def _audited(self, action: str, target: str, outcome: str = "ok", **detail) -> None:
        if self.audit:
            await self.audit.record(action, target, outcome, **detail)

    async def runner_git_auth(self, url: str) -> dict | None:
        """Credential for a runner's git task. Shared (workspace) tokens only go to owners' machines."""
        auth, connection = await self.git_auth_for(url)
        if connection is not None and connection.scope == SCOPE_WORKSPACE and not current_scope().is_owner:
            return None
        return auth


GIT_OPS = ("clone", "pull", "status", "diff", "log", "commit", "branch", "push")


def run_git_op(runner, task: dict) -> dict:
    """Execute one git task (used locally and by the runner). Errors become {"ok": False, ...}."""
    from secondme.infrastructure.connectors.git import GitError

    op, folder, auth = task["op"], task["folder"], task.get("auth")
    try:
        if op == "clone":
            data = runner.clone(task["url"], folder, task.get("branch", ""), auth)
        elif op == "pull":
            data = runner.pull(folder, auth)
        elif op == "status":
            data = runner.status(folder)
        elif op == "diff":
            data = runner.diff(folder)
        elif op == "log":
            data = {"commits": runner.log(folder)}
        elif op == "commit":
            data = runner.commit(folder, task.get("message", ""), task.get("identity"))
        elif op == "branch":
            data = runner.create_branch(folder, task.get("name", ""))
        elif op == "push":
            data = runner.push(folder, auth, allow_protected=bool(task.get("allow_protected")))
        else:
            return {"ok": False, "error": f"Unknown git operation {op!r}"}
        return {"ok": True, **data}
    except GitError as exc:
        return {"ok": False, "error": str(exc)}


def connection_view(connection: Connection) -> dict:
    data = to_view(connection, exclude=("secret_enc", "oauth_state_hash"))
    data["config"] = {k: v for k, v in connection.config.items() if k not in ("verifier",)}
    return data


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


__all__ = ["ConnectorService", "connection_view", "run_git_op", "KINDS"]
