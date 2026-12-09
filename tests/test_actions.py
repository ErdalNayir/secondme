"""The brain acting on connected apps: only connected tools, email needs approval, YouTube, background team runs."""

import asyncio
import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

import test_connectors
from conftest import API, data
from secondme.application.brain.runtime import _in_chat
from secondme.application.common.scope import use_scope
from secondme.infrastructure.connectors.factory import ConnectorFactory

SENT = []


def handler(request: httpx.Request) -> httpx.Response:
    if request.url.host == "gmail.googleapis.com" and request.url.path.endswith("/messages/send"):
        SENT.append(json.loads(request.content)["raw"])
        return httpx.Response(200, json={"id": "sent-1"})
    if request.url.host == "places.googleapis.com":
        assert request.headers["X-Goog-Api-Key"] == "maps-key"
        return httpx.Response(200, json={"places": [{"displayName": {"text": "Özdilek Bursa"}, "formattedAddress": "Bursa",
                                                     "location": {"latitude": 40.2, "longitude": 29.0}, "rating": 4.5}]})
    if request.url.host == "weather.googleapis.com":
        assert request.url.params["key"] == "maps-key"
        return httpx.Response(200, json={"weatherCondition": {"description": {"text": "Sunny"}},
                                         "temperature": {"degrees": 21.5}})
    if request.url.host == "www.googleapis.com" and request.url.path == "/youtube/v3/search":
        return httpx.Response(200, json={"items": [{"id": {"videoId": "dQw4w9WgXcQ"},
                                                    "snippet": {"title": "Llama talk", "channelTitle": "Meta"}}]})
    return test_connectors.handler(request)


@pytest.fixture()
def google(client):
    service = client.app.state.container.connectors
    original = service.factory
    service.factory = ConnectorFactory("https:file", transport=httpx.MockTransport(handler))
    start = data(client.post(f"{API}/connections/google/start", json={"name": "Actions Google", "client_id": "cid",
                                                                      "client_secret": "cs"}))
    state = parse_qs(urlparse(start["auth_url"]).query)["state"][0]
    client.get(f"{API}/connections/oauth/google/callback", params={"state": state, "code": "good-code"},
               headers={"Authorization": ""})
    yield service
    for c in data(client.get(f"{API}/connections", params={"kind": "google"}))["items"]:
        client.delete(f"{API}/connections/{c['id']}")
    service.factory = original


def _tools(client, admin_scope, connected):
    with use_scope(admin_scope):
        return {t.name: t for t in client.app.state.container.runtime.build_tools(connected=connected)}


def test_only_connected_apps_get_tools(client, admin_scope):
    names = set(_tools(client, admin_scope, set()))
    assert "gmail_send" not in names and "github_issues" not in names and "git_status" in names  # git is local
    google_only = set(_tools(client, admin_scope, {"google", "youtube"}))
    assert {"gmail_search", "gmail_send", "youtube_search", "drive_search", "calendar_events"} <= google_only
    assert "weather" not in google_only  # needs a Maps / API key
    assert "devops_my_work_items" not in google_only


def test_email_waits_for_approval_then_sends(client, admin_scope, google):
    tools = _tools(client, admin_scope, {"google"})
    with use_scope(admin_scope):
        prepared = asyncio.run(tools["gmail_send"].run({"to": "boss@example.com", "subject": "Weekly report",
                                                        "body": "All green."}))
    assert prepared["status"] == "waiting_for_approval" and SENT == []  # nothing sent yet
    waiting = data(client.get(f"{API}/approvals"))["items"]
    assert any(a["id"] == prepared["approval_id"] and a["payload"]["to"] == "boss@example.com" for a in waiting)
    notes = data(client.get(f"{API}/notifications"))["items"]
    assert any(n["title"].startswith("Approval needed") for n in notes)

    data(client.post(f"{API}/approvals/{prepared['approval_id']}/approve"))
    deadline = time.time() + 15
    while not SENT and time.time() < deadline:
        time.sleep(0.2)
    assert SENT, "the approved email was not sent"
    assert client.post(f"{API}/approvals/{prepared['approval_id']}/approve").status_code == 400  # only once
    audit = data(client.get(f"{API}/audit", params={"action": "email_sent"}))["items"]
    assert audit and audit[0]["target"].startswith("boss@example.com")


def test_rejected_email_is_never_sent(client, admin_scope, google):
    SENT.clear()
    tools = _tools(client, admin_scope, {"google"})
    with use_scope(admin_scope):
        prepared = asyncio.run(tools["gmail_send"].run({"to": "x@example.com", "subject": "No", "body": "no"}))
    data(client.post(f"{API}/approvals/{prepared['approval_id']}/reject"))
    time.sleep(0.5)
    assert SENT == [] and all(a["id"] != prepared["approval_id"] for a in data(client.get(f"{API}/approvals"))["items"])


def test_youtube_search(client, admin_scope, google):
    tools = _tools(client, admin_scope, {"google", "youtube"})
    with use_scope(admin_scope):
        videos = asyncio.run(tools["youtube_search"].run({"query": "llama"}))
    assert videos[0]["url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def test_team_from_chat_runs_in_background(client, admin_scope):
    tools = _tools(client, admin_scope, set())
    team = data(client.get(f"{API}/teams"))["items"][0]
    token = _in_chat.set(True)
    try:
        with use_scope(admin_scope):
            started = json.loads(asyncio.run(tools["run_team"].run({"name": team["name"], "task": "plan a cli"})))
    finally:
        _in_chat.reset(token)
    assert started["started"] and data(client.get(f"{API}/jobs/{started['job_id']}"))["kind"] == "team_run"


def test_api_key_tools_without_sign_in(client, admin_scope):
    service = client.app.state.container.connectors
    original = service.factory
    service.factory = ConnectorFactory("https:file", transport=httpx.MockTransport(handler))
    data(client.put(f"{API}/settings", json={"google_api_key": "yt-key", "google_maps_api_key": "maps-key"}))
    try:
        settings = data(client.get(f"{API}/settings"))
        assert settings["google_api_key_set"] and settings["google_maps_api_key_set"] and "maps-key" not in str(settings)
        with use_scope(admin_scope):
            kinds = asyncio.run(service.connected_kinds())
            assert {"youtube", "google_maps"} <= kinds and "google" not in kinds
            tools = {t.name: t for t in client.app.state.container.runtime.build_tools(connected=kinds)}
            assert "gmail_send" not in tools  # private Google data still needs sign-in
            videos = asyncio.run(tools["youtube_search"].run({"query": "llama"}))
            places = asyncio.run(tools["places_search"].run({"query": "Özdilek Bursa"}))
            weather = asyncio.run(tools["weather"].run({"place": "Bursa"}))
        assert videos[0]["video_id"] == "dQw4w9WgXcQ" and places[0]["name"] == "Özdilek Bursa"
        assert weather["condition"] == "Sunny" and weather["temperature_c"] == 21.5
    finally:
        data(client.put(f"{API}/settings", json={"clear_google_api_key": True, "clear_google_maps_api_key": True}))
        service.factory = original


def test_invented_video_links_are_caught(monkeypatch):
    from secondme.application.brain import runtime as rt
    from secondme.infrastructure.connectors import clients

    async def exists(video_id, transport=None):
        return video_id == "33uAQFmRIaA"

    monkeypatch.setattr(clients, "youtube_video_exists", exists)

    class Result:  # a tool returned 33uAQFmRIaA; the model also wrote a made-up id
        tool_executions = [type("E", (), {"result": '{"video_id": "dQw4w9WgXcQ"}'})()]

    answer = ("Real: https://www.youtube.com/watch?v=33uAQFmRIaA  Fake: https://youtu.be/Zv8W9M8B2eI  "
              "Tool: https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert asyncio.run(rt._invented_videos(answer, Result())) == ["Zv8W9M8B2eI"]
    assert "Zv8W9M8B2eI" not in rt._strip_video(answer, "Zv8W9M8B2eI")


def test_youtube_channel_latest(client, admin_scope):
    def yt(request):
        path = request.url.path
        if path.endswith("/channels"):
            assert request.url.params.get("forHandle") == "@RRaenee"
            return httpx.Response(200, json={"items": [{"snippet": {"title": "RRaenee", "customUrl": "@rraenee"},
                                                        "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]})
        if path.endswith("/playlistItems"):
            return httpx.Response(200, json={"items": [
                {"snippet": {"title": "Old"},
                 "contentDetails": {"videoId": "AAAAAAAAAAA", "videoPublishedAt": "2026-11-01T00:00:00Z"}},
                {"snippet": {"title": "New &amp; shiny"},
                 "contentDetails": {"videoId": "BBBBBBBBBBB", "videoPublishedAt": "2026-12-08T00:00:00Z"}}]})
        return httpx.Response(404, json={"error": {"message": "nope"}})

    service = client.app.state.container.connectors
    original = service.factory
    service.factory = ConnectorFactory("https:file", transport=httpx.MockTransport(yt))
    data(client.put(f"{API}/settings", json={"google_api_key": "yt-key"}))
    try:
        tools = _tools(client, admin_scope, {"youtube"})
        with use_scope(admin_scope):
            latest = asyncio.run(tools["youtube_channel_latest"].run({"channel": "@RRaenee"}))
        assert latest["channel"] == "RRaenee" and latest["videos"][0] == {
            "title": "New & shiny", "published": "2026-12-08T00:00:00Z", "video_id": "BBBBBBBBBBB",
            "url": "https://www.youtube.com/watch?v=BBBBBBBBBBB"}
    finally:
        data(client.put(f"{API}/settings", json={"clear_google_api_key": True}))
        service.factory = original
