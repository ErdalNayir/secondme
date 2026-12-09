"""Memory: dedupe, recall, project context, Claude Code import, MCP server and hooks."""

import asyncio
import io
import json

from conftest import data
from secondme.application.common.scope import use_scope

API = "/api/v1"


def test_remember_merges_near_duplicates(client):
    first = data(client.post(f"{API}/memories", json={"content": "We deploy the api with helm on the PCAI cluster",
                                                     "project": "C:/code/billing-api", "kind": "decision"}))
    assert first["created"] is True and first["memory"]["project"] == "billing-api"
    again = data(client.post(f"{API}/memories", json={"content": "we deploy the API with Helm on the PCAI cluster!",
                                                     "project": "billing-api", "importance": 5}))
    assert again["created"] is False and again["memory"]["importance"] == 5
    data(client.post(f"{API}/memories", json={"content": "Always answer short, no extra info", "kind": "preference"}))


def test_recall_and_project_context(client):
    data(client.post(f"{API}/memories", json={"content": "Postgres 16 is the database; migrations via alembic",
                                             "project": "billing-api"}))
    found = data(client.get(f"{API}/memories", params={"q": "database migrations"}))["items"]
    assert found and "Postgres" in found[0]["content"]

    context = data(client.get(f"{API}/memories/context", params={"project": "billing-api"}))
    md = context["markdown"]
    assert "About the user" in md and "answer short" in md      # global preference always included
    assert "helm" in md.lower() and "Postgres" in md           # project memories
    projects = {p["project"] for p in data(client.get(f"{API}/memories/projects"))["items"]}
    assert {"billing-api", ""} <= projects


def test_chat_remember_offline(client):
    answer = data(client.post(f"{API}/brain/chat", json={"message": "remember that I prefer pnpm over npm"}))
    assert answer["tools_used"] == ["remember"]
    assert data(client.get(f"{API}/memories", params={"q": "pnpm"}))["items"]


def test_import_claude_memories(client, tmp_path, admin_scope):
    memory_dir = tmp_path / "c--nowhere-My-Repo" / "memory"
    memory_dir.mkdir(parents=True)
    (memory_dir / "MEMORY.md").write_text("- index")
    (memory_dir / "short.md").write_text(
        "---\nname: short-answers\ndescription: \"answer short\"\nmetadata:\n  type: feedback\n---\n\nKeep answers short.\n")
    (memory_dir / "stack.md").write_text("---\nname: stack\ntype: project\n---\nBackend is Spring Boot 3.\n")

    service = client.app.state.container.memory
    with use_scope(admin_scope):
        result = asyncio.run(service.import_claude_memories(tmp_path))
        assert result["imported"] == 2
        assert asyncio.run(service.import_claude_memories(tmp_path))["imported"] == 0  # re-import updates only
    spring = data(client.get(f"{API}/memories", params={"q": "spring boot"}))["items"][0]
    assert spring["project"] == "Repo" and spring["source"] == "claude-code-import"


def _api(client):
    from secondme.client import ApiClient, ClientConfig

    token = client.headers["Authorization"].split()[1]
    return ApiClient(ClientConfig(server="http://testserver", token=token), http=client)


def test_mcp_server_tools(client, monkeypatch, tmp_path):
    from secondme import mcp_server

    monkeypatch.chdir(tmp_path)  # "auto" project = this folder's name
    server = mcp_server.build_server(api=_api(client))
    tools = {t.name for t in asyncio.run(server.list_tools())}
    assert {"project_context", "remember", "recall", "search_knowledge", "run_team"} <= tools

    asyncio.run(server.call_tool("remember", {"content": "Use ruff, line length 120", "kind": "decision"}))
    recalled = data(client.get(f"{API}/memories", params={"project": tmp_path.name}))["items"]
    assert recalled and recalled[0]["source"] == "mcp"


def test_session_start_hook_prints_context(client, monkeypatch, capsys):
    from secondme import hooks

    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(json.dumps({"cwd": "C:/work/billing-api"}).encode())))
    assert hooks.main(["session-start"], api=_api(client)) == 0
    out = capsys.readouterr().out
    assert out.startswith("# SecondMe memory — billing-api") and "Postgres" in out
