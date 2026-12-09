"""SecondMe MCP server — gives Claude Code, VS Code (agent mode) and any MCP client your
memory, knowledge base, skills and agent teams.

It runs on YOUR computer (Claude Code / VS Code start it over stdio) and talks to a
SecondMe server — local or remote — with your personal access token:

    secondme-client login --server https://secondme.company.com     # once
    claude mcp add --scope user secondme -- <python> -m secondme.mcp_server

Everything it does is scoped to your account and default workspace
(`secondme-client workspace <name>` to change it).
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import httpx

INSTRUCTIONS = """SecondMe is the user's second brain: long-term memory per project, their saved
tools/libraries/articles, reusable skills and agent teams (shared with their team workspaces).

- At the start of work on a project call `project_context` (pass the repo folder name as project).
- Call `remember` whenever a decision is made, the user states a preference/convention, or you learn
  a non-obvious fact about the project. Write memories so they make sense on their own later.
  Use project="" for things about the user that apply everywhere.
- Call `recall` before answering questions about past decisions or "how do we do X here".
- Call `search_knowledge` when the user needs a tool/library — prefer what they already saved.
- `save_url` any useful link the user shares."""


def _default_project() -> str:
    import os

    explicit = os.environ.get("SECONDME_PROJECT", "").strip()
    if explicit:
        return explicit
    cwd = Path.cwd()
    return "" if cwd in (Path.home(), Path(cwd.anchor)) else cwd.name


def build_server(api=None):
    from loguru import logger
    from mcp.server.mcpserver import MCPServer

    from secondme.client import ApiClient, ApiError, ClientConfig
    from secondme.infrastructure.services import background

    # stdout is the MCP channel: logs go to stderr only.
    logger.remove()
    logger.add(sys.stderr, level="WARNING")

    server_url = ""
    if api is None:
        config = ClientConfig.load()
        if not config.ready:
            logger.error("SecondMe client is not configured — run: secondme-client login --server <url>")
        api = ApiClient(config)
        server_url = config.server
        if server_url:
            # SecondMe on this computer isn't open? Start it in the background (doesn't block MCP startup).
            threading.Thread(target=background.ensure_running, args=(server_url,), daemon=True).start()
    default_project = _default_project()
    server = MCPServer("SecondMe", instructions=INSTRUCTIONS)

    def proj(value: str | None) -> str:
        return default_project if value in (None, "auto") else value

    def call(fn, *args, **kwargs):
        try:
            try:
                return fn(*args, **kwargs)
            except httpx.TransportError:
                if not (server_url and background.ensure_running(server_url)):
                    raise RuntimeError("SecondMe is not running and could not be started — open the SecondMe app") from None
                return fn(*args, **kwargs)
        except ApiError as exc:
            hint = " (run `secondme-client login`)" if exc.status in (401, 403) else ""
            raise RuntimeError(f"SecondMe: {exc}{hint}") from exc

    @server.tool()
    async def project_context(project: str = "auto", focus: str = "") -> str:
        """Briefing for a project: the user's global preferences, the project's key memories
        (decisions, conventions, facts) and related tools they saved. Call this first.

        Args:
            project: Repo/folder name. "auto" = the folder this server was started in.
            focus: Optional topic to prioritise, e.g. "auth" or "deployment".
        """
        return call(api.get, "/memories/context", project=proj(project), q=focus)["markdown"]

    @server.tool()
    async def remember(content: str, kind: str = "fact", project: str = "auto", importance: int = 3,
                       title: str = "", tags: list[str] | None = None) -> dict:
        """Save a long-term memory. Near-duplicates are merged automatically.

        Args:
            content: Self-contained memory text (include the why, not just the what).
            kind: fact | decision | preference | feedback | todo | reference | user | project.
            project: Repo/folder name; "auto" = current folder; "" = global (about the user, applies everywhere).
            importance: 1 trivia .. 5 critical (4-5 are always included in project_context).
            title: Optional short title.
            tags: Optional tags.
        """
        data = call(api.post, "/memories", {"content": content, "kind": kind, "project": proj(project),
                                            "importance": max(1, min(importance, 5)), "title": title,
                                            "tags": tags or [], "source": "mcp"})
        return {"id": data["memory"]["id"], "created": data["created"], "project": data["memory"]["project"] or "(global)"}

    @server.tool()
    async def recall(query: str, project: str = "auto", limit: int = 8) -> list[dict]:
        """Find memories relevant to a question (project memories + global ones).

        Args:
            query: What you want to remember about.
            project: Repo/folder name; "auto" = current folder; "" = search all projects.
            limit: Max memories (1-30).
        """
        project_name = proj(project)
        items = call(api.get, "/memories", q=query, project=project_name or None)["items"]
        if project_name:  # global memories always apply too
            items += [m for m in call(api.get, "/memories", q=query, project="")["items"] if m not in items]
        return [{"id": m["id"], "project": m["project"] or "(global)", "kind": m["kind"], "importance": m["importance"],
                 "content": m["content"], "updated": m["updated_at"][:10]} for m in items[: max(1, min(limit, 30))]]

    @server.tool()
    async def update_memory(memory_id: str, content: str = "", importance: int = 0, kind: str = "") -> dict:
        """Correct or re-prioritise a memory (e.g. a decision changed).

        Args:
            memory_id: Id from recall.
            content: New text (empty = unchanged).
            importance: 1-5 (0 = unchanged).
            kind: New kind (empty = unchanged).
        """
        changes = {k: v for k, v in {"content": content, "importance": importance, "kind": kind}.items() if v}
        call(api.patch, f"/memories/{memory_id}", changes)
        return {"updated": True}

    @server.tool()
    async def forget(memory_id: str) -> dict:
        """Delete a memory that is wrong or obsolete.

        Args:
            memory_id: Id from recall.
        """
        call(api.delete, f"/memories/{memory_id}")
        return {"deleted": True}

    @server.tool()
    async def search_knowledge(query: str, limit: int = 8) -> list[dict]:
        """Search the user's saved tools, libraries, articles and notes.

        Args:
            query: Keywords, e.g. "pdf table extraction python".
            limit: Max results.
        """
        items = call(api.get, "/resources", q=query, limit=max(1, min(limit, 30)))["items"]
        return [{k: r.get(k) for k in ("title", "url", "summary", "tags", "category")} for r in items]

    @server.tool()
    async def save_url(url: str, note: str = "") -> dict:
        """Save a link to the user's knowledge base (fetched, summarized, tagged).

        Args:
            url: Full http(s) URL.
            note: Why it matters.
        """
        data = call(api.post, "/resources/url", {"url": url, "note": note})
        return {"created": data["created"], "title": data["resource"]["title"], "tags": data["resource"]["tags"]}

    @server.tool()
    async def save_note(title: str, text: str, tags: list[str] | None = None) -> dict:
        """Save a note (snippet, how-to, idea) to the knowledge base.

        Args:
            title: Short title.
            text: The note.
            tags: Optional tags.
        """
        data = call(api.post, "/resources/note", {"title": title, "text": text, "tags": tags or []})
        return {"id": data["id"], "tags": data["tags"]}

    @server.tool()
    async def list_skills() -> list[dict]:
        """The user's SecondMe skills (reusable procedures)."""
        return [{"name": s["name"], "description": s["description"]} for s in call(api.get, "/skills")["items"]]

    @server.tool()
    async def run_skill(name: str, input: str) -> str:
        """Run a SecondMe skill with SecondMe's own model and return its result.

        Args:
            name: Skill name from list_skills.
            input: Input for the skill.
        """
        skill = next((s for s in call(api.get, "/skills")["items"] if s["name"].lower() == name.lower()), None)
        if skill is None:
            return f"No skill named {name!r}."
        return call(api.post, f"/skills/{skill['id']}/run", {"input": input})["output"]

    @server.tool()
    async def list_teams() -> list[dict]:
        """The user's agent teams (with orchestration mode)."""
        return [{"name": t["name"], "goal": t["goal"], "mode": t["mode"]} for t in call(api.get, "/teams")["items"]]

    @server.tool()
    async def run_team(name: str, task: str, folder: str = "") -> str:
        """Hand a task to one of the user's agent teams (each agent may use a different model) and return
        the result. Teams with worker agents write code into `folder`.

        Args:
            name: Team name from list_teams.
            task: What the team should do.
            folder: Absolute project folder for worker agents (local installs; on a shared server the runner does this).
        """
        team = next((t for t in call(api.get, "/teams")["items"] if t["name"].lower() == name.lower()), None)
        if team is None:
            return f"No team named {name!r}."
        run = call(api.post, f"/teams/{team['id']}/run", {"task": task, "workdir": folder})
        return run["output"] + ("\n\nFiles changed:\n" + "\n".join(run["files"]) if run.get("files") else "")

    return server


def main() -> None:
    build_server().run("stdio")


if __name__ == "__main__":
    main()
