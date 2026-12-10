"""Code runner + files, brain-made tools (approved), HTTP / MCP tools, watches (alarms), Outlook."""

import asyncio
import io
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pandas as pd
import pytest

from corewishlib.ai import ToolError

from conftest import API, data
from secondme.application.common.scope import use_scope
from secondme.infrastructure.connectors.factory import ConnectorFactory

FIXTURES = Path(__file__).parent / "fixtures"


def _tools(client, admin_scope, names=None):
    with use_scope(admin_scope):
        return {t.name: t for t in asyncio.run(client.app.state.container.runtime.all_tools(names, connected=set()))}


# ---------------------------------------------------------------- files + code

def test_upload_then_analyse_and_chart(client, admin_scope):
    buf = io.BytesIO()
    pd.DataFrame({"month": ["Jan", "Feb", "Mar"], "sales": [120, 180, 150]}).to_excel(buf, index=False)
    up = data(client.post(f"{API}/files", files=[("files", ("sales.xlsx", buf.getvalue(),
                                                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))]))
    assert up["items"][0]["name"] == "sales.xlsx"
    tools = _tools(client, admin_scope)
    with use_scope(admin_scope):
        preview = asyncio.run(tools["read_file"].run({"name": "sales.xlsx"}))
        out = asyncio.run(tools["run_python"].run({"code": (
            "import pandas as pd, matplotlib.pyplot as plt\n"
            "df = pd.read_excel('sales.xlsx')\nprint('best', df.loc[df.sales.idxmax(), 'month'])\n"
            "df.plot(x='month', y='sales', kind='bar')\nplt.show()\n")}))
    assert preview["sheets"][0]["first_rows"][1][:2] == ["Jan", "120"]
    assert out["ok"] and "best Feb" in out["output"] and any(f["name"].startswith("chart_") for f in out["files"])
    chart = next(f for f in out["files"] if f["kind"] == "image")
    image = client.get(chart["url"])
    assert image.status_code == 200 and image.content[:4] == b"\x89PNG"
    assert client.get(f"{API}/files/download/..%2F..%2Fsecret.key").status_code == 404  # no path tricks
    listed = data(client.get(f"{API}/files"))
    assert {"sales.xlsx", chart["name"]} <= {f["name"] for f in listed["items"]}


def test_brain_saves_code_as_a_tool_after_approval(client, admin_scope):
    tools = _tools(client, admin_scope)
    with use_scope(admin_scope):
        proposed = asyncio.run(tools["create_tool"].run({
            "name": "vat_calc", "description": "Add Turkish VAT (20%) to a net price.",
            "code": "def run(net: float):\n    return {'gross': round(net * 1.2, 2)}\n",
            "parameters": json.dumps({"type": "object", "properties": {"net": {"type": "number"}}, "required": ["net"]})}))
    assert proposed["status"] == "waiting_for_approval"
    assert "vat_calc" not in _tools(client, admin_scope)  # not usable before approval
    again = {"name": "vat_calc", "description": "same again", "code": "def run():\n    return 1\n"}
    with use_scope(admin_scope), pytest.raises(ToolError, match="already waiting"):  # never proposed twice
        asyncio.run(tools["create_tool"].run(again))
    data(client.post(f"{API}/approvals/{proposed['approval_id']}/approve"))
    deadline = time.time() + 20
    while time.time() < deadline and "vat_calc" not in _tools(client, admin_scope):
        time.sleep(0.3)
    tools = _tools(client, admin_scope)
    with use_scope(admin_scope):
        result = asyncio.run(tools["vat_calc"].run({"net": 100}))
    assert result["result"] == {"gross": 120.0}
    with use_scope(admin_scope), pytest.raises(ToolError, match="already exists"):  # use it, don't recreate it
        asyncio.run(tools["create_tool"].run(again))
    catalog = data(client.get(f"{API}/brain/tools"))["items"]  # agents / skills can pick it too
    assert any(t["name"] == "vat_calc" and t["group"] == "custom" for t in catalog)


# ---------------------------------------------------------------- HTTP + MCP tools

@pytest.fixture()
def http_api():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = parse_qs(urlparse(self.path).query)
            body = json.dumps({"path": urlparse(self.path).path, "city": query.get("city", [""])[0],
                               "auth": self.headers.get("X-Api-Key", "")}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_http_tool(client, admin_scope, http_api):
    created = data(client.post(f"{API}/tools/custom", json={
        "kind": "http", "name": "stock_api", "description": "Stock of a product in a city.",
        "config": {"method": "GET", "url": http_api + "/stock/{sku}", "auth_header": "X-Api-Key",
                   "params": [{"name": "sku", "description": "Product code"}, {"name": "city", "description": "City"}]},
        "secret": "s3cr3t"}))
    assert created["has_secret"] and "s3cr3t" not in json.dumps(created)
    tools = _tools(client, admin_scope)
    with use_scope(admin_scope):
        reply = json.loads(asyncio.run(tools["stock_api"].run({"sku": "A 1", "city": "Bursa"})))
    assert reply == {"path": "/stock/A%201", "city": "Bursa", "auth": "s3cr3t"}
    data(client.delete(f"{API}/tools/custom/{created['id']}"))


def test_mcp_server_tools(client, admin_scope):
    created = data(client.post(f"{API}/tools/custom", json={
        "kind": "mcp", "name": "tiny", "config": {"transport": "stdio", "command": sys.executable,
                                                  "args": [str(FIXTURES / "tiny_mcp_server.py")]}}))
    assert [t["name"] for t in created["config"]["tools"]] == ["add"]
    tools = _tools(client, admin_scope)
    with use_scope(admin_scope):
        assert asyncio.run(tools["tiny__add"].run({"a": 2, "b": 40})) == "42"
    assert client.post(f"{API}/tools/custom", json={"kind": "http", "name": "run_python", "description": "x",
                                                    "config": {"url": "https://x.y"}}).status_code == 400  # built-in name
    data(client.delete(f"{API}/tools/custom/{created['id']}"))


# ---------------------------------------------------------------- watches

MAILBOX = [{"id": "m1", "subject": "Old invoice"}]


def gmail_handler(request: httpx.Request) -> httpx.Response:
    import test_connectors

    if request.url.host == "gmail.googleapis.com":
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json={"messages": [{"id": m["id"]} for m in MAILBOX]})
        mid = request.url.path.rsplit("/", 1)[-1]
        mail = next(m for m in MAILBOX if m["id"] == mid)
        return httpx.Response(200, json={"snippet": "...", "payload": {"headers": [
            {"name": "Subject", "value": mail["subject"]}, {"name": "From", "value": "bank@example.com"}]}})
    return test_connectors.handler(request)


def test_watch_alerts_only_on_new_mail(client, admin_scope):
    service = client.app.state.container.connectors
    original = service.factory
    service.factory = ConnectorFactory("https:file", transport=httpx.MockTransport(gmail_handler))
    start = data(client.post(f"{API}/connections/google/start", json={"name": "Watch Google", "client_id": "cid",
                                                                      "client_secret": "cs"}))
    state = parse_qs(urlparse(start["auth_url"]).query)["state"][0]
    client.get(f"{API}/connections/oauth/google/callback", params={"state": state, "code": "good-code"},
               headers={"Authorization": ""})
    try:
        watch = data(client.post(f"{API}/watches", json={"kind": "gmail", "label": "Bank mail", "query": "from:bank"}))
        assert watch["seen"] == 1  # the existing mail does not alert
        container = client.app.state.container
        assert asyncio.run(container.watches.check_all()) == 0
        MAILBOX.insert(0, {"id": "m2", "subject": "New invoice 42"})
        assert asyncio.run(container.watches.check_all()) == 1
        notes = data(client.get(f"{API}/notifications"))["items"]
        assert any(n["title"] == "Bank mail: New invoice 42" for n in notes)
        assert data(client.get(f"{API}/watches"))["items"][0]["hits"] == 1
        data(client.delete(f"{API}/watches/{watch['id']}"))
    finally:
        for c in data(client.get(f"{API}/connections", params={"kind": "google"}))["items"]:
            client.delete(f"{API}/connections/{c['id']}")
        service.factory = original


# ---------------------------------------------------------------- Outlook (Microsoft Graph, mocked)

SENT_OUTLOOK = []


def graph_handler(request: httpx.Request) -> httpx.Response:
    url = request.url
    if url.host == "login.microsoftonline.com":
        form = parse_qs(request.content.decode())
        token = {"access_token": "at", "expires_in": 3600, "refresh_token": "rt-2" if form["grant_type"] == ["refresh_token"] else "rt-1"}
        return httpx.Response(200, json=token)
    if url.path == "/v1.0/me":
        return httpx.Response(200, json={"mail": "erdal@ozdilek.com.tr"})
    if url.path == "/v1.0/me/mailFolders/inbox/messages":
        return httpx.Response(200, json={"value": [{"id": "o1", "subject": "Budget", "isRead": False, "bodyPreview": "Q1",
                                                    "from": {"emailAddress": {"name": "Ali", "address": "ali@x.com"}}}]})
    if url.path == "/v1.0/me/sendMail":
        SENT_OUTLOOK.append(json.loads(request.content))
        return httpx.Response(202)
    return httpx.Response(404, json={"error": {"message": f"unexpected {url}"}})


def test_outlook_sign_in_read_and_send_with_approval(client, admin_scope):
    service = client.app.state.container.connectors
    original = service.factory
    service.factory = ConnectorFactory("https:file", transport=httpx.MockTransport(graph_handler))
    try:
        assert client.post(f"{API}/connections/microsoft/start", json={}).status_code == 400  # not set up yet
        data(client.put(f"{API}/connections/microsoft/app", json={"client_id": "11111111-2222-3333-4444-555555555555"}))
        app = data(client.get(f"{API}/connections/microsoft/app"))
        assert app["configured"] and app["redirect_uri"].startswith("http://localhost:")
        start = data(client.post(f"{API}/connections/microsoft/start", json={"name": "Work mail"}))
        query = parse_qs(urlparse(start["auth_url"]).query)
        assert query["code_challenge_method"] == ["S256"] and "Mail.Send" in query["scope"][0]
        page = client.get(f"{API}/connections/oauth/microsoft/callback", params={"state": query["state"][0], "code": "c"},
                          headers={"Authorization": ""})
        assert "Connected erdal@ozdilek.com.tr" in page.text
        with use_scope(admin_scope):
            kinds = asyncio.run(service.connected_kinds())
            assert "microsoft" in kinds
            tools = {t.name: t for t in client.app.state.container.runtime.build_tools(connected=kinds)}
            inbox = asyncio.run(tools["outlook_recent"].run({}))
            prepared = asyncio.run(tools["outlook_send"].run({"to": "ali@x.com", "subject": "Re: Budget", "body": "OK"}))
        assert inbox[0]["subject"] == "Budget" and inbox[0]["unread"]
        assert prepared["status"] == "waiting_for_approval" and SENT_OUTLOOK == []
        data(client.post(f"{API}/approvals/{prepared['approval_id']}/approve"))
        deadline = time.time() + 15
        while not SENT_OUTLOOK and time.time() < deadline:
            time.sleep(0.2)
        assert SENT_OUTLOOK and SENT_OUTLOOK[0]["message"]["toRecipients"][0]["emailAddress"]["address"] == "ali@x.com"
    finally:
        for c in data(client.get(f"{API}/connections", params={"kind": "microsoft"}))["items"]:
            client.delete(f"{API}/connections/{c['id']}")
        client.put(f"{API}/connections/microsoft/app", json={"clear": True})
        service.factory = original


def test_youtube_channel_alert(client, admin_scope):
    uploads = [{"id": "AAAAAAAAAAA", "title": "Old video", "at": "2026-11-01T00:00:00Z"}]

    def yt(request):
        if request.url.path.endswith("/channels"):
            return httpx.Response(200, json={"items": [{"snippet": {"title": "RRaenee", "customUrl": "@rraenee"},
                                                        "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]})
        if request.url.path.endswith("/playlistItems"):
            return httpx.Response(200, json={"items": [{"snippet": {"title": u["title"]},
                                                        "contentDetails": {"videoId": u["id"], "videoPublishedAt": u["at"]}}
                                                       for u in uploads]})
        return httpx.Response(404, json={})

    service = client.app.state.container.connectors
    original = service.factory
    service.factory = ConnectorFactory("https:file", transport=httpx.MockTransport(yt))
    data(client.put(f"{API}/settings", json={"google_api_key": "yt-key"}))
    try:
        watch = data(client.post(f"{API}/watches", json={"kind": "youtube_channel", "label": "RRaenee", "query": "@RRaenee"}))
        assert watch["seen"] == 1
        uploads.insert(0, {"id": "BBBBBBBBBBB", "title": "Brand new", "at": "2026-12-09T10:00:00Z"})
        assert asyncio.run(client.app.state.container.watches.check_all()) == 1
        note = next(n for n in data(client.get(f"{API}/notifications"))["items"] if n["title"] == "RRaenee: Brand new")
        assert note["link"] == "https://www.youtube.com/watch?v=BBBBBBBBBBB"
        data(client.delete(f"{API}/watches/{watch['id']}"))
    finally:
        data(client.put(f"{API}/settings", json={"clear_google_api_key": True}))
        service.factory = original
