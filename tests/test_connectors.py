"""Connectors: GitHub, Azure DevOps, Google OAuth, git — with mocked services (no network)."""

import asyncio
import json
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import text

from conftest import API, data, login_headers
from secondme.application.common.scope import use_scope
from secondme.infrastructure.connectors.factory import ConnectorFactory
from secondme.infrastructure.connectors.git import GitError, GitRunner
from secondme.infrastructure.database.session import engine

GH_TOKEN = "ghp_SUPERSECRET_token_123"
ADO_TOKEN = "ado-pat-SUPERSECRET-456"
CALLS: list[httpx.Request] = []


def handler(request: httpx.Request) -> httpx.Response:
    CALLS.append(request)
    url, method = request.url, request.method
    host, path = url.host, url.path
    auth = request.headers.get("authorization", "")
    if host == "api.github.com":
        if auth != f"Bearer {GH_TOKEN}":
            return httpx.Response(401, json={"message": "Bad credentials"})
        if path == "/user":
            return httpx.Response(200, json={"login": "octo"})
        if path == "/user/repos":
            return httpx.Response(200, json=[{"full_name": "octo/app", "private": True, "default_branch": "main",
                                              "clone_url": "https://github.com/octo/app.git",
                                              "html_url": "https://github.com/octo/app"}])
        if path == "/repos/octo/app/issues" and method == "GET":
            return httpx.Response(200, json=[
                {"number": 7, "title": "Login is slow", "state": "open", "html_url": "https://github.com/octo/app/issues/7",
                 "user": {"login": "amy"}, "labels": [{"name": "bug"}], "assignees": []},
                {"number": 8, "title": "a PR", "state": "open", "html_url": "x", "user": {"login": "a"},
                 "pull_request": {}}])
        if path == "/repos/octo/app/issues" and method == "POST":
            body = json.loads(request.content)
            return httpx.Response(201, json={"number": 9, "html_url": f"https://github.com/octo/app/issues/9#{body['title']}"})
        return httpx.Response(404, json={"message": "Not Found"})
    if host == "dev.azure.com":
        if not auth.startswith("Basic "):
            return httpx.Response(401, text="unauthorized")
        if path == "/acme/_apis/connectionData":
            return httpx.Response(200, json={"authenticatedUser": {"providerDisplayName": "Erdal"}})
        if path == "/acme/_apis/wit/wiql":
            assert "@Me" in json.loads(request.content)["query"]
            return httpx.Response(200, json={"workItems": [{"id": 101}]})
        if path == "/acme/_apis/wit/workitems" or path.startswith("/acme/_apis/wit/workitems/"):
            if method == "PATCH":
                ops = json.loads(request.content)
                assert request.headers["content-type"] == "application/json-patch+json"
                state = next(o["value"] for o in ops if o["path"] == "/fields/System.State")
                return httpx.Response(200, json={"id": 101, "fields": {"System.Title": "Fix login", "System.State": state}})
            return httpx.Response(200, json={"value": [{"id": 101, "fields": {
                "System.Title": "Fix login", "System.State": "Active", "System.WorkItemType": "Task",
                "System.TeamProject": "Shop", "System.AssignedTo": {"displayName": "Erdal"}}}]})
        if path == "/acme/Shop/_apis/wit/workitems/$Bug" and method == "POST":
            return httpx.Response(200, json={"id": 102, "fields": {"System.Title": "Crash", "System.State": "New"}})
        return httpx.Response(404, json={"message": "nope"})
    if host == "oauth2.googleapis.com":
        form = parse_qs(request.content.decode())
        if form["grant_type"] == ["authorization_code"]:
            assert form["code_verifier"][0] and form["code"] == ["good-code"]
            return httpx.Response(200, json={"access_token": "at", "refresh_token": "google-refresh-SECRET", "expires_in": 3600})
        return httpx.Response(200, json={"access_token": "at2", "expires_in": 3600})
    if host == "openidconnect.googleapis.com":
        return httpx.Response(200, json={"email": "erdal@example.com"})
    if host == "gmail.googleapis.com":
        if path.endswith("/messages"):
            return httpx.Response(200, json={"messages": [{"id": "m1"}]})
        return httpx.Response(200, json={"snippet": "Sprint review at 3pm", "payload": {"headers": [
            {"name": "Subject", "value": "Sprint review"}, {"name": "From", "value": "pm@example.com"}]}})
    return httpx.Response(404, json={"message": f"unexpected {url}"})


@pytest.fixture()
def connectors(client):
    service = client.app.state.container.connectors
    original = service.factory
    service.factory = ConnectorFactory("https:file", transport=httpx.MockTransport(handler))
    yield service
    service.factory = original


def _bob(client):
    users = {u["email"] for u in data(client.get(f"{API}/admin/users"))["items"]}
    if "bob@example.com" not in users:
        data(client.post(f"{API}/admin/users", json={"email": "bob@example.com", "password": "bob-pass-1234"}))
    return login_headers(client, "bob@example.com", "bob-pass-1234")


def _github(client, **extra):
    return data(client.post(f"{API}/connections", json={"kind": "github", "name": "My GitHub", "token": GH_TOKEN, **extra}))


# ---------------------------------------------------------------- GitHub

def test_github_connection_is_tested_and_token_never_leaves(client, connectors):
    created = _github(client)
    assert created["status"] == "active" and created["account"] == "octo"
    listing = client.get(f"{API}/connections").text
    assert GH_TOKEN not in listing and "secret_enc" not in listing
    with engine.connect() as c:
        stored = c.execute(text("SELECT secret_enc FROM connections WHERE id = :id"), {"id": created["id"]}).scalar()
    assert stored and GH_TOKEN not in stored  # encrypted at rest

    bad = data(client.post(f"{API}/connections", json={"kind": "github", "name": "Bad", "token": "wrong"}))
    assert bad["status"] == "error" and "token invalid" in bad["status_detail"]
    data(client.delete(f"{API}/connections/{bad['id']}"))


def test_github_issues_and_create_issue_is_audited(client, connectors):
    _github(client, name="GH issues")
    issues = data(client.get(f"{API}/connectors/github/issues", params={"repo": "octo/app"}))["items"]
    assert [i["number"] for i in issues] == [7]  # PRs filtered out
    created = data(client.post(f"{API}/connectors/github/issues", json={"repo": "octo/app", "title": "Add dark mode"}))
    assert created["number"] == 9
    feed = data(client.get(f"{API}/activity"))["items"]
    assert any(e["kind"] == "github_issue_created" for e in feed)
    # no path tricks in API paths
    assert client.get(f"{API}/connectors/github/issues", params={"repo": "../../user"}).status_code == 400


def test_brain_tools_use_connections(client, connectors, admin_scope):
    _github(client, name="GH tools")
    tools = {t.name: t for t in client.app.state.container.runtime.build_tools()}
    assert {"github_issues", "devops_my_work_items", "gmail_search", "git_push"} <= set(tools)
    with use_scope(admin_scope):
        repos = asyncio.run(tools["github_repos"].run({}))
    assert repos[0]["full_name"] == "octo/app"


# ---------------------------------------------------------------- Azure DevOps

def test_azure_devops_work_items(client, connectors):
    bad = client.post(f"{API}/connections", json={"kind": "azure_devops", "token": ADO_TOKEN,
                                                  "config": {"org_url": "https://dev.azure.com"}})
    assert bad.status_code == 400
    conn = data(client.post(f"{API}/connections", json={"kind": "azure_devops", "name": "Acme", "token": ADO_TOKEN,
                                                        "config": {"org_url": "https://dev.azure.com/acme/",
                                                                   "default_project": "Shop"}}))
    assert conn["status"] == "active" and conn["account"] == "Erdal" and conn["config"]["org_url"].endswith("/acme")
    items = data(client.get(f"{API}/connectors/devops/work-items"))["items"]
    assert items[0]["id"] == 101 and items[0]["assigned_to"] == "Erdal"
    updated = data(client.patch(f"{API}/connectors/devops/work-items/101", json={"state": "Resolved", "comment": "done"}))
    assert updated["state"] == "Resolved"
    bug = data(client.post(f"{API}/connectors/devops/work-items", json={"title": "Crash", "item_type": "Bug"}))
    assert bug["id"] == 102  # default project used
    sent = [r for r in CALLS if r.url.host == "dev.azure.com"]
    assert all(r.url.params.get("api-version") == "7.1" for r in sent)


# ---------------------------------------------------------------- visibility & roles

def test_personal_connections_are_private_and_shared_ones_follow_roles(client, connectors):
    bob = _bob(client)
    mine = _github(client, name="Admin personal")
    assert mine["id"] not in {c["id"] for c in data(client.get(f"{API}/connections", headers=bob))["items"]}

    team = data(client.post(f"{API}/workspaces", json={"name": "Connector Team"}))
    admin_team = {"X-Workspace": team["id"]}
    data(client.post(f"{API}/workspaces/current/members", json={"email": "bob@example.com", "role": "editor"},
                     headers=admin_team))
    bob_team = {**bob, "X-Workspace": team["id"]}
    # editors can't add shared connections; owners can
    assert client.post(f"{API}/connections", headers=bob_team, json={"kind": "github", "token": GH_TOKEN,
                                                                      "scope": "workspace"}).status_code == 403
    shared = data(client.post(f"{API}/connections", headers=admin_team,
                              json={"kind": "github", "name": "Team GH", "token": GH_TOKEN, "scope": "workspace"}))
    assert shared["id"] in {c["id"] for c in data(client.get(f"{API}/connections", headers=bob_team))["items"]}
    assert data(client.get(f"{API}/connectors/github/repos", headers=bob_team))["items"]  # editor may use it
    assert client.delete(f"{API}/connections/{shared['id']}", headers=bob_team).status_code == 403

    data(client.post(f"{API}/workspaces/current/members", json={"email": "bob@example.com", "role": "viewer"},
                     headers=admin_team))
    assert client.get(f"{API}/connectors/github/repos", headers=bob_team).status_code == 403  # viewers can't


def test_server_mode_restricts_hosts(client, connectors, admin_scope):
    from corewishlib.exceptions import BusinessException

    connectors._is_server = True
    try:
        with use_scope(admin_scope), pytest.raises(BusinessException):
            asyncio.run(connectors.create("github", "evil", "personal", {"base_url": "https://169.254.169.254/api"}, "t"))
        with use_scope(admin_scope), pytest.raises(BusinessException):
            asyncio.run(connectors.create("github", "plain", "personal", {"base_url": "http://api.github.com"}, "t"))
    finally:
        connectors._is_server = False


# ---------------------------------------------------------------- Google OAuth

def test_google_oauth_pkce_single_use_state(client, connectors):
    start = data(client.post(f"{API}/connections/google/start", json={"client_id": "cid.apps", "client_secret": "csecret"}))
    query = parse_qs(urlparse(start["auth_url"]).query)
    assert query["code_challenge_method"] == ["S256"] and "gmail.readonly" in query["scope"][0]
    assert query["redirect_uri"][0].endswith("/api/v1/connections/oauth/google/callback")
    state = query["state"][0]

    anonymous = {"Authorization": ""}
    forged = client.get(f"{API}/connections/oauth/google/callback", params={"state": "forged", "code": "good-code"},
                        headers=anonymous)
    assert forged.status_code == 200 and "invalid" in forged.text
    ok = client.get(f"{API}/connections/oauth/google/callback", params={"state": state, "code": "good-code"},
                    headers=anonymous)
    assert "Connected erdal@example.com" in ok.text
    again = client.get(f"{API}/connections/oauth/google/callback", params={"state": state, "code": "good-code"},
                       headers=anonymous)
    assert "invalid" in again.text  # single use

    google = [c for c in data(client.get(f"{API}/connections", params={"kind": "google"}))["items"]
              if c["account"] == "erdal@example.com"]
    assert google and "refresh" not in json.dumps(google) and "csecret" not in json.dumps(google)
    mails = data(client.get(f"{API}/connectors/google/gmail", params={"q": "sprint"}))["items"]
    assert mails[0]["subject"] == "Sprint review"


# ---------------------------------------------------------------- git

def _git(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture()
def origin(tmp_path) -> Path:
    seed = tmp_path / "seed"
    seed.mkdir()
    _git("init", "-b", "main", cwd=seed)
    (seed / "README.md").write_text("hello")
    _git("add", "-A", cwd=seed)
    _git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-m", "init", cwd=seed)
    bare = tmp_path / "origin.git"
    _git("clone", "--bare", str(seed), str(bare))
    return bare


def test_git_clone_branch_commit_push(client, connectors, origin, tmp_path):
    folder = tmp_path / "work" / "app"
    cloned = data(client.post(f"{API}/git/clone", json={"folder": str(folder), "url": origin.as_uri()}))
    assert cloned["branch"] == "main" and (folder / "README.md").exists()

    (folder / "feature.txt").write_text("new")
    status = data(client.post(f"{API}/git/status", json={"folder": str(folder)}))
    assert not status["clean"] and any("feature.txt" in c for c in status["changes"])
    # protected branch: refused unless a person explicitly confirms
    data(client.post(f"{API}/git/commit", json={"folder": str(folder), "message": "Add feature"}))
    refused = client.post(f"{API}/git/push", json={"folder": str(folder)})
    assert refused.status_code == 400 and "protected" in refused.json()["message"]

    data(client.post(f"{API}/git/branch", json={"folder": str(folder), "name": "feature/x"}))
    pushed = data(client.post(f"{API}/git/push", json={"folder": str(folder)}))
    assert pushed["branch"] == "feature/x"
    heads = subprocess.run(["git", "branch", "--list"], cwd=origin, capture_output=True, text=True).stdout
    assert "feature/x" in heads
    log = data(client.post(f"{API}/git/log", json={"folder": str(folder)}))["commits"]
    assert log[0]["subject"] == "Add feature"
    assert client.post(f"{API}/git/branch", json={"folder": str(folder), "name": "--upload-pack=x"}).status_code == 400


def test_git_runner_hides_credentials_and_rejects_bad_urls(tmp_path, origin):
    runner = GitRunner("https:file")
    repo = tmp_path / "r"
    runner.clone(origin.as_uri(), str(repo))
    out = runner.run(["config", "--list"], repo, auth={"host": "https://example.com/", "header": "Authorization: Basic SECRETX"})
    assert "SECRETX" not in out and "***" in out
    assert "SECRETX" not in (repo / ".git" / "config").read_text()  # never written to disk
    with pytest.raises(GitError):
        GitRunner("https").clone("https://user:pw@github.com/o/r.git", str(tmp_path / "x"))
    with pytest.raises(GitError):
        GitRunner("https").clone("ext::sh -c touch% /tmp/pwned", str(tmp_path / "y"))
    with pytest.raises(GitError):
        GitRunner("https").clone(origin.as_uri(), str(tmp_path / "z"))  # file:// not allowed by default


def test_runner_gets_git_credential_just_in_time(client, connectors):
    _github(client, name="GH runner")
    runner = data(client.post(f"{API}/runners/register", json={"name": "git-laptop"}))
    url = "https://github.com/octo/app.git"
    box = {}
    thread = threading.Thread(target=lambda: box.update(r=client.post(f"{API}/git/clone", json={
        "folder": "C:/code/app", "url": url, "runner_id": runner["id"]})))
    thread.start()
    task = None
    deadline = time.time() + 15
    while task is None and time.time() < deadline:
        task = data(client.get(f"{API}/runners/{runner['id']}/next", params={"wait": 2}))
    assert task and task["git"]["op"] == "clone" and "auth" not in task["git"]  # no secret in the queue

    bob = _bob(client)
    assert client.post(f"{API}/runners/tasks/{task['id']}/git-auth", json={"url": url}, headers=bob).status_code in (403, 404)
    assert client.post(f"{API}/runners/tasks/{task['id']}/git-auth",
                       json={"url": "https://evil.example/x.git"}).status_code == 400  # must match the task
    auth = data(client.post(f"{API}/runners/tasks/{task['id']}/git-auth", json={"url": url}))
    assert auth["host"] == "https://github.com/" and auth["header"].startswith("Authorization: Basic ")

    data(client.post(f"{API}/runners/tasks/{task['id']}/result", json={
        "ok": True, "output": "cloned", "data": {"folder": "C:/code/app", "branch": "main"}}))
    thread.join(20)
    assert box["r"].status_code == 200 and box["r"].json()["data"]["branch"] == "main"
    # finished: no more credentials for this task
    assert client.post(f"{API}/runners/tasks/{task['id']}/git-auth", json={"url": url}).status_code == 404


def test_one_click_google_sign_in(client, connectors):
    # not set up yet: a clear message instead of asking every user for Google Cloud credentials
    first = client.post(f"{API}/connections/google/start", json={"name": "Google"})
    if not data(client.get(f"{API}/connections/google/app"))["configured"]:
        assert first.status_code == 400 and "isn't set up" in first.json()["message"]
    assert client.put(f"{API}/connections/google/app", json={"client_id": "nope", "client_secret": "x"}).status_code == 400
    data(client.put(f"{API}/connections/google/app",
                    json={"client_id": "123-abc.apps.googleusercontent.com", "client_secret": "APP-SECRET-xyz"}))
    info = data(client.get(f"{API}/connections/google/app"))
    assert info["configured"] and info["source"] == "settings" and "APP-SECRET" not in str(info)
    stored = (client.app.state.container.settings.home_dir / "google_oauth.json").read_text()
    assert "APP-SECRET" not in stored  # encrypted at rest

    start = data(client.post(f"{API}/connections/google/start", json={"name": "Mine"}))  # one click
    assert "client_id=123-abc.apps.googleusercontent.com" in start["auth_url"]

    bob = _bob(client)
    assert client.put(f"{API}/connections/google/app", headers=bob,
                      json={"client_id": "evil.apps.googleusercontent.com", "client_secret": "x"}).status_code == 403
    data(client.put(f"{API}/connections/google/app", json={"clear": True}))
    assert not data(client.get(f"{API}/connections/google/app"))["configured"]
