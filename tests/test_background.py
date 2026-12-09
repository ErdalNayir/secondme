"""Background server: auto-start on demand, single instance, start at login, stop (no real processes/registry)."""

import io
import json
import sys

from conftest import API, data
from secondme.infrastructure.services import background


def test_ensure_running_starts_only_local_servers(monkeypatch):
    spawned = []
    state = {"up": False}
    monkeypatch.setattr(background, "is_running", lambda url, timeout=1.0: state["up"])

    def fake_spawn(port=None):
        spawned.append(port)
        state["up"] = True

    monkeypatch.setattr(background, "spawn", fake_spawn)
    assert background.ensure_running("https://secondme.company.com") is False and spawned == []  # never remote
    assert background.ensure_running("http://127.0.0.1:8765", wait=2) is True and spawned == [8765]
    assert background.ensure_running("http://127.0.0.1:8765") is True and spawned == [8765]  # already up


def test_launch_command_has_no_console():
    command = background.launch_command()
    assert command[-3:] == ["-m", "secondme.desktop", "--background"]
    if sys.platform == "win32" and command[0].lower().endswith(("python.exe", "pythonw.exe")):
        assert command[0].lower().endswith("pythonw.exe")


def test_single_instance_lock():
    first = background.acquire_instance_lock()
    assert first is not None
    try:
        assert background.acquire_instance_lock() is None  # a second background server must not start
    finally:
        first.close()
    again = background.acquire_instance_lock()
    assert again is not None
    again.close()


def test_background_api_autostart_and_stop(client, monkeypatch):
    calls = []
    monkeypatch.setattr(background, "set_autostart", lambda enabled: calls.append(enabled) or "test")
    monkeypatch.setattr(background, "autostart_enabled", lambda: bool(calls and calls[-1]))

    status = data(client.get(f"{API}/system/background"))
    assert status["background"] is False and status["autostart"] is False and "--background" in status["command"]
    assert data(client.put(f"{API}/system/background/autostart", json={"enabled": True}))["autostart"] is True
    assert calls == [True]

    # this test process isn't a background server: stop is refused
    assert client.post(f"{API}/system/background/stop").status_code == 400
    stopped = []
    monkeypatch.setattr(background, "STOP_SERVER", lambda: stopped.append(True))
    assert data(client.post(f"{API}/system/background/stop"))["stopping"] is True and stopped == [True]


def test_prompt_hook_never_waits_for_the_server(monkeypatch):
    from secondme import hooks
    from secondme.client import ClientConfig

    waits = []
    monkeypatch.setattr(ClientConfig, "load", classmethod(lambda cls: cls(server="http://127.0.0.1:1", token="t")))
    monkeypatch.setattr(background, "is_running", lambda url, timeout=1.0: False)
    monkeypatch.setattr(background, "ensure_running", lambda url, wait=25.0: waits.append(wait) or False)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps({"prompt": "hi", "cwd": "x"}).encode())))
    assert hooks.main(["prompt"]) == 0 and waits == [0]
