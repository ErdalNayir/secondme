"""Background jobs, live progress, cancel, local runners, LLM proxy."""

import asyncio
import sys
import time
from pathlib import Path

import pytest

from corewishlib.ai import Message

from conftest import API, data, login_headers
from secondme.application.common.scope import use_scope

PY = Path(sys.executable).as_posix()


def wait_job(client, job_id, headers=None, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = data(client.get(f"{API}/jobs/{job_id}", headers=headers or {}))
        if job["status"] in ("done", "failed", "cancelled"):
            return job
        time.sleep(0.2)
    raise AssertionError(f"job {job_id} did not finish: {job}")


def _api(client, headers=None):
    from secondme.client import ApiClient, ClientConfig

    token = (headers or client.headers)["Authorization"].split()[1]
    return ApiClient(ClientConfig(server="http://testserver", token=token), http=client)


def _by_name(client, kind):
    return {i["name"]: i for i in data(client.get(f"{API}/{kind}"))["items"]}


def test_team_run_as_background_job_with_live_events(client):
    team = _by_name(client, "teams")["Research Pipeline"]
    job = data(client.post(f"{API}/jobs", json={"kind": "team_run", "target_id": team["id"], "input": "plan a cli"}))
    assert job["status"] == "queued"
    done = wait_job(client, job["id"])
    assert done["status"] == "done", done
    kinds = [e["kind"] for e in data(client.get(f"{API}/jobs/{job['id']}"))["events"]]
    assert kinds[0] == "start" and kinds.count("step_done") == 3
    assert [s["agent"] for s in done["result"]["steps"]] == ["Scout", "Architect", "Critic"]
    assert data(client.get(f"{API}/jobs/{job['id']}", params={"since": 2}))["events"][0]["kind"] != "start"  # incremental
    assert any(j["id"] == job["id"] for j in data(client.get(f"{API}/jobs"))["items"])


def test_cancel_running_job(client, admin_scope):
    jobs = client.app.state.container.jobs

    async def sleepy(job):
        from secondme.application.common import progress

        for _ in range(100):
            progress.emit("heartbeat")
            await asyncio.sleep(0.1)
        return {}

    jobs.register("sleepy", sleepy)
    with use_scope(admin_scope):
        job = client.portal.call(jobs.create, "sleepy", "sleepy", {})
    time.sleep(0.5)
    data(client.post(f"{API}/jobs/{job.id}/cancel"))
    assert wait_job(client, job.id)["status"] == "cancelled"


def test_runner_executes_worker_on_users_computer(client, tmp_path):
    runner = data(client.post(f"{API}/runners/register", json={"name": "laptop", "platform": "test"}))
    script = "import pathlib; pathlib.Path('app.py').write_text('print(42)')"
    worker = data(client.post(f"{API}/agents", json={"name": "Runner Dev", "role": "a developer", "worker": "cli",
                                                    "worker_config": {"command": f'"{PY}" -c "{script}"', "timeout": 60}}))
    architect = _by_name(client, "agents")["Architect"]
    team = data(client.post(f"{API}/teams", json={"name": "Remote Squad", "goal": "build", "mode": "sequential",
                                                 "member_ids": [architect["id"], worker["id"]]}))
    folder = tmp_path / "remote-app"
    job = data(client.post(f"{API}/jobs", json={"kind": "team_run", "target_id": team["id"], "input": "build it",
                                               "workdir": str(folder), "runner_id": runner["id"]}))

    # --- meanwhile, on "the user's computer": the runner picks up the task
    from secondme.runner import run_task

    task = data(client.get(f"{API}/runners/{runner['id']}/next", params={"wait": 15}))
    assert task and task["profile"]["name"] == "Runner Dev" and task["workdir"] == str(folder)
    result = run_task(_api(client), task, roots=[tmp_path])
    assert result["ok"] and result["files"] == ["+ app.py"]
    data(client.post(f"{API}/runners/tasks/{task['id']}/result", json=result))

    done = wait_job(client, job["id"])
    assert done["status"] == "done" and done["result"]["files"] == ["+ app.py"]
    assert (folder / "app.py").read_text() == "print(42)"
    assert any(e["kind"] == "runner" for e in data(client.get(f"{API}/jobs/{job['id']}"))["events"])


def test_runner_belongs_to_its_owner(client):
    runner = data(client.post(f"{API}/runners/register", json={"name": "admin-pc"}))
    users = {u["email"] for u in data(client.get(f"{API}/admin/users"))["items"]}
    if "carol@example.com" not in users:
        data(client.post(f"{API}/admin/users", json={"email": "carol@example.com", "password": "carol-pass-123"}))
    carol = login_headers(client, "carol@example.com", "carol-pass-123")
    team = _by_name(client, "teams")  # admin's; carol has her own starter teams
    carol_team = {t["name"]: t for t in data(client.get(f"{API}/teams", headers=carol))["items"]}["Build Squad"]
    hijack = client.post(f"{API}/jobs", headers=carol, json={"kind": "team_run", "target_id": carol_team["id"],
                                                              "input": "x", "workdir": "C:/x", "runner_id": runner["id"]})
    assert hijack.status_code == 403
    assert client.get(f"{API}/runners/{runner['id']}/next", params={"wait": 0}, headers=carol).status_code == 403
    assert team  # admin data untouched


def test_runner_refuses_folders_outside_its_roots(client, tmp_path):
    from secondme.runner import run_task

    task = {"profile": {"id": "x", "name": "Dev", "role": "dev", "worker": "coder"}, "instruction": "hi",
            "workdir": str(Path.home()), "workspace_id": ""}
    result = run_task(_api(client), task, roots=[tmp_path])
    assert not result["ok"] and "Refused" in result["output"]


def test_llm_proxy_round_trip(client):
    from secondme.runner import RemoteChatModel

    response = asyncio.run(RemoteChatModel(_api(client), "").complete([Message.user("hello there")], system="You are Dev, a dev."))
    assert response.stop_reason == "end_turn" and "offline" in response.message.content


def test_server_mode_requires_a_runner_for_folders(admin_scope):
    from corewishlib.exceptions import BusinessException

    from secondme.application.common.behaviors import PermissionBehavior
    from secondme.application.jobs.use_cases import StartRunCommand

    behavior = PermissionBehavior(is_server=True)

    async def ok():
        return "ran"

    with use_scope(admin_scope):
        with pytest.raises(BusinessException):
            asyncio.run(behavior.handle(StartRunCommand(kind="team_run", target_id="t", input="x", workdir="C:/x"), ok))
        assert asyncio.run(behavior.handle(StartRunCommand(kind="team_run", target_id="t", input="x", workdir="C:/x",
                                                           runner_id="r1"), ok)) == "ran"
