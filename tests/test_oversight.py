"""TLS trust for providers (self-signed / private CA), the audit log, and notifications (alarms)."""

import asyncio
import datetime
import json
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from sqlalchemy import text

from conftest import ADMIN, API, data, login_headers
from secondme.application.common.scope import use_scope
from secondme.infrastructure.database.session import engine
from secondme.infrastructure.services import tls


def _self_signed(tmp_path):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
            .sign(key, hashes.SHA256()))
    cert_file, key_file = tmp_path / "cert.pem", tmp_path / "key.pem"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()))
    return cert_file, key_file


@pytest.fixture()
def private_server(tmp_path):
    """An HTTPS 'LiteLLM' with a self-signed certificate (like a private PCAI endpoint)."""
    cert_file, key_file = _self_signed(tmp_path)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # an OpenAI-compatible chat completion
            body = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "m", "choices": [
                {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "OK"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert_file, key_file)
    # handshake lazily in each request thread: a failed/stalled client can't block the others
    server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"https://localhost:{server.server_address[1]}"
    server.shutdown()


# ---------------------------------------------------------------- TLS

def test_self_signed_provider_fails_then_works_when_pinned(client, admin_scope, private_server):
    info = data(client.post(f"{API}/settings/providers/certificate", json={"url": private_server + "/v1"}))
    assert info["subject"] == "CN=localhost" and info["self_signed"] and not info["trusted_by_system"]
    assert len(info["sha256"].split(":")) == 32

    saved = data(client.post(f"{API}/settings/providers", json={
        "name": "Private LiteLLM", "type": "openai", "model": "m", "base_url": private_server + "/v1", "api_key": "k" * 12}))
    pid = next(p["id"] for p in saved["providers"] if p["name"] == "Private LiteLLM")
    failed = data(client.post(f"{API}/settings/providers/{pid}/test"))
    assert not failed["ok"] and failed.get("certificate"), failed

    # custom mode needs a certificate; junk is refused
    assert client.post(f"{API}/settings/providers", json={"id": pid, "type": "openai", "model": "m",
                                                          "tls_mode": "custom"}).status_code == 400
    assert client.post(f"{API}/settings/providers", json={"id": pid, "type": "openai", "model": "m", "tls_mode": "custom",
                                                          "ca_pem": "not a cert"}).status_code == 400
    pinned = data(client.post(f"{API}/settings/providers", json={"id": pid, "type": "openai", "model": "m",
                                                                 "base_url": private_server + "/v1",
                                                                 "tls_mode": "custom", "ca_pem": info["pem"]}))
    public = next(p for p in pinned["providers"] if p["id"] == pid)
    assert public["tls_mode"] == "custom" and public["ca_info"]["sha256"] == info["sha256"] and "ca_pem" not in public
    ok = data(client.post(f"{API}/settings/providers/{pid}/test"))
    assert ok["ok"] and ok["reply"] == "OK", ok
    with use_scope(admin_scope):
        client.app.state.container.settings_store.delete_provider(pid)


def test_tls_modes(private_server):
    assert tls.verify_for({"mode": "insecure"}) is False
    assert isinstance(tls.verify_for(None), ssl.SSLContext)
    assert tls.is_certificate_error(RuntimeError("x")) is False
    pem = tls.fetch_certificate(private_server)["pem"]
    assert tls.custom_context(pem).verify_flags & ssl.VERIFY_X509_PARTIAL_CHAIN


# ---------------------------------------------------------------- audit log

def _audit(client, headers=None, **params):
    return data(client.get(f"{API}/audit", params={"page_size": 100, **params}, headers=headers or {}))["items"]


def test_commands_are_audited_without_secrets(client):
    saved = data(client.post(f"{API}/settings/providers", json={"name": "Audited", "type": "openai", "model": "m",
                                                                "base_url": "http://localhost:9/v1", "api_key": "sk-TOPSECRET-1234"}))
    event = next(e for e in _audit(client, action="save_provider") if e["target"] == "Audited")
    assert event["outcome"] == "ok" and event["actor_email"] == ADMIN["email"]
    assert "TOPSECRET" not in json.dumps(event) and event["detail"]["provider"]["api_key"] == "[redacted]"
    assert event["ip"]  # recorded per request
    pid = next(p["id"] for p in saved["providers"] if p["name"] == "Audited")
    data(client.delete(f"{API}/settings/providers/{pid}"))  # don't leave an unreachable model as the default
    assert any(e["action"] == "delete_provider" for e in _audit(client, action="delete_provider"))


def test_denied_and_sign_in_events(client):
    users = {u["email"] for u in data(client.get(f"{API}/admin/users"))["items"]}
    if "dora@example.com" not in users:
        data(client.post(f"{API}/admin/users", json={"email": "dora@example.com", "password": "dora-pass-123"}))
    team = data(client.post(f"{API}/workspaces", json={"name": "Audit Team"}))
    admin_team = {"X-Workspace": team["id"]}
    data(client.post(f"{API}/workspaces/current/members", json={"email": "dora@example.com", "role": "viewer"},
                     headers=admin_team))
    dora = {**login_headers(client, "dora@example.com", "dora-pass-123"), "X-Workspace": team["id"]}
    assert client.post(f"{API}/skills", json={"name": "x", "instructions": "y"}, headers=dora).status_code == 403
    denied = _audit(client, admin_team, outcome="denied")
    assert any(e["action"] == "create_skill" and e["actor_email"] == "dora@example.com" for e in denied)
    assert any(e["action"] == "member_added" for e in _audit(client, admin_team))
    assert client.get(f"{API}/audit", headers=dora).status_code == 403  # viewers can't read the audit log

    # a wrong password: recorded in dora's own log + an alarm for her
    assert client.post(f"{API}/auth/login", json={"email": "dora@example.com", "password": "wrong-pass"},
                       headers={"Authorization": ""}).status_code == 401
    dora_personal = login_headers(client, "dora@example.com", "dora-pass-123")
    alarms = data(client.get(f"{API}/notifications", headers=dora_personal))
    assert any(n["title"] == "Failed sign-in to your account" for n in alarms["items"])
    assert any("added to" in n["title"] for n in alarms["items"])  # membership notice
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM audit_events WHERE action='login_failed' AND actor_email='dora@example.com'")
                         ).scalar() >= 1
    # unknown accounts only reach the admins' system log
    client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "x"}, headers={"Authorization": ""})
    assert any(e["target"] == "nobody@example.com" for e in _audit(client, system=True))
    assert client.get(f"{API}/audit", params={"system": True}, headers=dora_personal).status_code == 403


# ---------------------------------------------------------------- notifications

def test_finished_runs_notify_and_can_be_read(client):
    skill = data(client.get(f"{API}/skills"))["items"][0]
    job = data(client.post(f"{API}/jobs", json={"kind": "skill_run", "target_id": skill["id"], "input": "hi"}))
    deadline = time.time() + 20
    while time.time() < deadline and data(client.get(f"{API}/jobs/{job['id']}"))["status"] not in ("done", "failed"):
        time.sleep(0.2)
    mine = data(client.get(f"{API}/notifications"))
    finished = next(n for n in mine["items"] if n["title"].endswith(skill["name"]) or skill["name"] in n["title"])
    assert finished["level"] in ("success", "error") and finished["link"].startswith("#/skills")
    assert mine["unread"] >= 1
    after = data(client.post(f"{API}/notifications/{finished['id']}/read"))
    assert after["unread"] == mine["unread"] - 1
    assert data(client.post(f"{API}/notifications/read-all"))["unread"] == 0


def test_notifier_dedupes_and_calls_listeners(client, admin_scope):
    from secondme.application.notifications.service import Notifier

    notifier = client.app.state.container.notifier
    seen = []
    Notifier.listeners.append(seen.append)
    try:
        first = asyncio.run(notifier.notify(admin_scope.user_id, "error", "Disk on fire", dedupe_minutes=10))
        second = asyncio.run(notifier.notify(admin_scope.user_id, "error", "Disk on fire", dedupe_minutes=10))
    finally:
        Notifier.listeners.remove(seen.append)
    assert first is not None and second is None and [n.title for n in seen] == ["Disk on fire"]
