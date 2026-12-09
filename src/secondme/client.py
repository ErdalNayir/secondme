"""SecondMe client — how your computer talks to a SecondMe server (local or remote).

Used by the MCP server (Claude Code / VS Code), the Claude Code hooks and the
`secondme-client` command. Configuration, first match wins:
  1. env SECONDME_SERVER / SECONDME_TOKEN / SECONDME_WORKSPACE
  2. ~/.secondme/client.json  (written by `secondme-client login`)

    secondme-client login --server https://secondme.company.com      # asks email + password, stores a token
    secondme-client login --server http://127.0.0.1:8765 --token smt_...
    secondme-client status
    secondme-client workspace <id-or-name>                            # default workspace for MCP/hooks
    secondme-client import-claude                                     # your ~/.claude skills + memories -> server
    secondme-client runner [--root C:/code]                           # run worker agents on this computer
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import platform
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx

CONFIG_DIR = Path(os.environ.get("SECONDME_HOME") or Path.home() / ".secondme").expanduser()
CONFIG_FILE = CONFIG_DIR / "client.json"


@dataclass
class ClientConfig:
    server: str = ""
    token: str = ""
    workspace: str = ""

    @classmethod
    def load(cls) -> ClientConfig:
        data = {}
        if CONFIG_FILE.exists():
            try:
                data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}
        return cls(
            server=(os.environ.get("SECONDME_SERVER") or data.get("server") or "").rstrip("/"),
            token=os.environ.get("SECONDME_TOKEN") or data.get("token") or "",
            workspace=os.environ.get("SECONDME_WORKSPACE") or data.get("workspace") or "",
        )

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps({"server": self.server, "token": self.token, "workspace": self.workspace},
                                          indent=2), encoding="utf-8")
        try:
            CONFIG_FILE.chmod(0o600)
        except OSError:
            pass

    @property
    def ready(self) -> bool:
        return bool(self.server and self.token)


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"{status}: {message}")
        self.status = status


class ApiClient:
    """Thin JSON client for /api/v1 (returns the `data` field)."""

    def __init__(self, config: ClientConfig | None = None, http: httpx.Client | None = None, timeout: float = 900):
        self.config = config or ClientConfig.load()
        headers = {"Authorization": f"Bearer {self.config.token}"} if self.config.token else {}
        if self.config.workspace:
            headers["X-Workspace"] = self.config.workspace
        # `http` lets tests pass FastAPI's TestClient (an httpx.Client) instead of the network.
        self._http = http or httpx.Client(base_url=self.config.server, timeout=timeout)
        self._headers = headers

    def for_workspace(self, workspace_id: str) -> ApiClient:
        """Same credentials, acting in another workspace (the runner works across your workspaces)."""
        clone = ApiClient.__new__(ApiClient)
        clone.config, clone._http = self.config, self._http
        clone._headers = {**self._headers, **({"X-Workspace": workspace_id} if workspace_id else {})}
        return clone

    def request(self, method: str, path: str, **kwargs):
        response = self._http.request(method, "/api/v1" + path, headers={**self._headers, **kwargs.pop("headers", {})},
                                      **kwargs)
        try:
            body = response.json()
        except ValueError:
            body = {}
        if response.status_code >= 400 or body.get("success") is False:
            raise ApiError(response.status_code, str(body.get("detail") or body.get("message") or response.text[:300]))
        return body.get("data")

    def get(self, path: str, **params):
        return self.request("GET", path, params={k: v for k, v in params.items() if v is not None})

    def post(self, path: str, body: dict | None = None):
        return self.request("POST", path, json=body or {})

    def patch(self, path: str, body: dict):
        return self.request("PATCH", path, json=body)

    def delete(self, path: str):
        return self.request("DELETE", path)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _login(args) -> int:
    server = args.server.rstrip("/")
    token = args.token
    if not token:
        email = args.email or input("Email: ").strip()
        password = getpass.getpass("Password: ")
        with httpx.Client(base_url=server, timeout=30) as http:
            response = http.post("/api/v1/auth/login", json={"email": email, "password": password})
            if response.status_code != 200:
                print(f"Login failed: {response.json().get('detail', response.text)}", file=sys.stderr)
                return 1
            session = response.json()["data"]["token"]
            created = http.post("/api/v1/auth/tokens", json={"name": f"client · {platform.node()}"},
                                headers={"Authorization": f"Bearer {session}"})
            token = created.json()["data"]["token"]
    config = ClientConfig(server=server, token=token, workspace=ClientConfig.load().workspace)
    me = ApiClient(config).get("/auth/me")
    config.save()
    print(f"Signed in to {server} as {me['user']['email']}. Token saved to {CONFIG_FILE}")
    return 0


def _status(_args) -> int:
    config = ClientConfig.load()
    if not config.ready:
        print("Not signed in. Run: secondme-client login --server <url>")
        return 1
    me = ApiClient(config).get("/auth/me")
    print(f"Server:    {config.server}\nUser:      {me['user']['email']}\nWorkspace: {me['workspace']['id']} ({me['workspace']['role']})")
    for ws in me["workspaces"]:
        print(f"  - {ws['name']} [{ws['kind']}, {ws['role']}]  {ws['id']}")
    return 0


def _workspace(args) -> int:
    config = ClientConfig.load()
    workspaces = ApiClient(config).get("/workspaces")["items"]
    match = next((w for w in workspaces if args.workspace in (w["id"], w["name"])), None)
    if not match:
        print("No such workspace. Options: " + ", ".join(w["name"] for w in workspaces), file=sys.stderr)
        return 1
    config.workspace = match["id"]
    config.save()
    print(f"Default workspace: {match['name']}")
    return 0


def _import_claude(_args) -> int:
    """Upload this computer's Claude Code skills and memories to the server."""
    from secondme.application.memory.service import PERSONAL_KINDS, decode_claude_project, parse_frontmatter
    from secondme.infrastructure.services.integrations import IntegrationService

    api = ApiClient()
    skills = {s["name"].lower(): s for s in api.get("/skills")["items"]}
    added = updated = 0
    for spec in IntegrationService(CONFIG_DIR).read_claude_skills():
        existing = skills.get(spec["name"].lower())
        if existing and existing.get("source") == "claude-code":
            api.patch(f"/skills/{existing['id']}", {"description": spec["description"], "instructions": spec["instructions"]})
            updated += 1
        elif not existing:
            api.post("/skills", {"name": spec["name"], "description": spec["description"],
                                 "instructions": spec["instructions"] or spec["description"], "source": "claude-code"})
            added += 1
    print(f"Skills: {added} added, {updated} updated")

    count = 0
    projects_dir = Path.home() / ".claude" / "projects"
    for memory_dir in projects_dir.glob("*/memory") if projects_dir.exists() else []:
        project = decode_claude_project(memory_dir.parent.name)
        for file in memory_dir.glob("*.md"):
            if file.name.upper() == "MEMORY.MD":
                continue
            meta, body = parse_frontmatter(file.read_text(encoding="utf-8", errors="ignore"))
            if not body.strip():
                continue
            kind = (meta.get("type") or "fact").lower()
            personal = kind in PERSONAL_KINDS
            api.post("/memories", {
                "content": body[:20000], "project": "" if personal else project,
                "kind": kind if kind in ("fact", "decision", "preference", "feedback", "todo", "reference", "user",
                                         "project", "session") else "fact",
                "title": (meta.get("description") or meta.get("name") or file.stem)[:120],
                "importance": 4 if personal else 3, "source": "claude-code-import",
                "external_id": f"{platform.node()}:{file.resolve().as_posix()}",
            })
            count += 1
    print(f"Memories: {count} sent (re-imports update instead of duplicating)")
    return 0


def _runner(args) -> int:
    from secondme.runner import run

    roots = [Path(r).expanduser().resolve() for r in (args.root or [str(Path.home())])]
    return run(ApiClient(), args.name or platform.node(), roots)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="secondme-client", description="Connect this computer to a SecondMe server")
    sub = parser.add_subparsers(dest="command", required=True)
    login = sub.add_parser("login", help="Sign in and store an access token")
    login.add_argument("--server", required=True, help="e.g. https://secondme.company.com or http://127.0.0.1:8765")
    login.add_argument("--token", help="An existing personal access token (smt_...)")
    login.add_argument("--email")
    sub.add_parser("status", help="Show server, user and workspaces")
    ws = sub.add_parser("workspace", help="Set the default workspace for MCP and hooks")
    ws.add_argument("workspace", help="Workspace id or name")
    sub.add_parser("import-claude", help="Upload your Claude Code skills and memories")
    runner = sub.add_parser("runner", help="Run worker agents (coder / Claude Code / CLI) on this computer")
    runner.add_argument("--name", help="Runner name (default: computer name)")
    runner.add_argument("--root", action="append", help="Allowed project folder root (repeatable; default: your home)")
    args = parser.parse_args(argv)
    try:
        commands = {"login": _login, "status": _status, "workspace": _workspace, "import-claude": _import_claude,
                    "runner": _runner}
        return commands[args.command](args)
    except (ApiError, httpx.HTTPError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
