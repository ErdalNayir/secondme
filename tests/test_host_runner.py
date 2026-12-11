"""The desktop app runs a shared server's worker agents on this computer by itself (no runner command)."""

import asyncio
import json
import threading

import httpx

from conftest import API, data
from secondme.infrastructure.services.host_runner import HostRunner


def fake_server(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/v1/auth/login":
        body = json.loads(request.content)
        if body["password"] != "right":
            return httpx.Response(401, json={"detail": "Wrong email or password"})
        return httpx.Response(200, json={"data": {"token": "session"}})
    if request.url.path == "/api/v1/auth/tokens":
        assert request.headers["authorization"] == "Bearer session"
        return httpx.Response(200, json={"data": {"token": "smt_runner"}})
    if request.url.path == "/api/v1/auth/me":
        ok = request.headers["authorization"] == "Bearer smt_runner"
        return httpx.Response(200 if ok else 401, json={"data": {"user": {"email": "me@x.com"}}})
    return httpx.Response(404)


def test_sign_in_once_then_it_serves_in_the_background(tmp_path):
    served, running = [], threading.Event()

    def serve(config, stop, on_online):
        served.append(config)
        on_online({"id": "r1"})
        running.set()
        stop.wait(5)

    runner = HostRunner(tmp_path, 8765, serve=serve, transport=httpx.MockTransport(fake_server))
    wrong = None
    try:
        asyncio.run(runner.connect("https://sm.company.com", "me@x.com", "wrong"))
    except ValueError as exc:
        wrong = str(exc)
    assert "Wrong email or password" in wrong and not runner.status()["connected"]

    status = asyncio.run(runner.connect("https://sm.company.com/", "me@x.com", "right"))
    assert running.wait(5) and served[0]["server"] == "https://sm.company.com" and served[0]["token"] == "smt_runner"
    assert status["connected"] and runner.status()["state"] == "online"
    assert json.loads((tmp_path / "runner.json").read_text())["token"] == "smt_runner"

    # next start of SecondMe: it serves again without asking
    again = HostRunner(tmp_path, 8765, serve=serve)
    assert again.config()["server"] == "https://sm.company.com"

    runner.disconnect()
    assert runner.status() == {"available": True, "connected": False, "server": "", "name": "", "state": "off", "error": ""}


def test_uses_an_existing_client_login_but_never_this_app_itself(tmp_path):
    client = tmp_path / "client.json"
    client.write_text(json.dumps({"server": "http://127.0.0.1:8765", "token": "smt_local"}))
    assert HostRunner(tmp_path, 8765).config() is None  # that is this SecondMe: workers already run here
    client.write_text(json.dumps({"server": "https://sm.company.com", "token": "smt_x"}))
    assert HostRunner(tmp_path, 8765).config()["token"] == "smt_x"
    assert HostRunner(tmp_path, 8765, is_server=True).status()["connected"] is False


def test_host_runner_endpoints(client):
    status = data(client.get(f"{API}/host-runner"))
    assert status["available"] is True and status["connected"] is False
    response = client.post(f"{API}/host-runner", json={"server": "https://sm.company.com"})
    assert response.status_code == 400  # neither a password nor a token
