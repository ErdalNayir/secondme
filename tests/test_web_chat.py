"""Chat with web search: SecondMe searches and reads pages first, the answer comes with sources."""

import json

import pytest

from conftest import API, data


class FakeWeb:
    def __init__(self, ok=True):
        self.ok = ok
        self.queries = []

    def available(self):
        return True

    async def search(self, query, limit=5):
        self.queries.append(query)
        if not self.ok:
            raise RuntimeError("DuckDuckGo blocked the request")
        return [{"title": "Erdal Nayir — AI engineer", "url": "https://example.com/erdal", "snippet": "Works on AI."},
                {"title": "Profile", "url": "https://example.org/p", "snippet": "Bursa."}]


@pytest.fixture()
def web(client):
    runtime = client.app.state.container.runtime
    original = runtime.web
    runtime.web = FakeWeb()
    yield runtime.web
    runtime.web = original


def test_web_mode_searches_first_and_returns_sources(client, web):
    r = data(client.post(f"{API}/brain/chat", json={"message": "Erdal Nayir kimdir", "web": True}))
    assert web.queries == ["Erdal Nayir kimdir"]
    assert [s["url"] for s in r["sources"]] == ["https://example.com/erdal", "https://example.org/p"]
    assert r["tools_used"][0] == "web_search" and not r["web_error"]
    # a short follow-up keeps the subject of the previous question in the search
    data(client.post(f"{API}/brain/chat", json={"message": "nerede okudu", "web": True,
                                                "conversation_id": r["conversation_id"]}))
    assert web.queries[-1] == "Erdal Nayir kimdir nerede okudu"


def test_without_web_mode_nothing_is_searched_up_front(client, web):
    r = data(client.post(f"{API}/brain/chat", json={"message": "hello"}))
    assert web.queries == [] and r["sources"] == []


def test_web_failure_is_reported(client, web):
    web.ok = False
    r = data(client.post(f"{API}/brain/chat", json={"message": "Musa Peker kimdir", "web": True}))
    assert "blocked" in r["web_error"] and r["sources"] == []


def test_answer_checks(client, monkeypatch):
    import asyncio

    from secondme.infrastructure.connectors import clients

    runtime = client.app.state.container.runtime

    async def alive(url, hooks=None):
        return "made-up" not in url

    monkeypatch.setattr(clients, "url_alive", alive)

    class Execution:
        name, arguments, result = "web_search", {}, "https://made-up.example/returned-by-a-tool"

    answer = "See https://made-up.example/invented and https://made-up.example/returned-by-a-tool and https://ok.example/x."
    dead = asyncio.run(runtime._dead_links(answer, [Execution()], []))
    assert dead == ["https://made-up.example/invented"]  # tool-returned links are trusted, real ones pass

    class Reviewer:
        async def complete(self, messages, tools=(), system=None):
            content = 'Sure: {"ok": false, "issues": ["The sales total 999 is not in the tool results"]}'
            return type("R", (), {"message": type("M", (), {"content": content})()})()

    monkeypatch.setattr(runtime._models, "get_model", lambda provider_id=None: Reviewer())
    issues = asyncio.run(runtime._review("sum the sales", "Total is 999", [Execution()], []))
    assert issues == ["The sales total 999 is not in the tool results"]


def test_chat_streams_live_steps(client, web):
    events = []
    with client.stream("POST", f"{API}/brain/chat/stream", json={"message": "Erdal Nayir kimdir", "web": True}) as response:
        assert response.status_code == 200 and response.headers["content-type"].startswith("text/event-stream")
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    kinds = [e.get("kind") for e in events if e["type"] == "progress"]
    assert kinds[0] == "thinking" and "web" in kinds
    assert any("Searching the web" in e.get("message", "") for e in events if e["type"] == "progress")
    assert events[-1]["type"] == "done" and events[-1]["data"]["sources"]
