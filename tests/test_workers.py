"""Workers: folder sandbox, built-in coder, CLI worker, Claude Code worker, team runs in a project folder."""

import asyncio
import sys
from pathlib import Path

import pytest

from corewishlib.ai import ScriptedChatModel, ToolCall

from conftest import data
from secondme.domain.entities import AgentProfile
from secondme.infrastructure.services.workers import WorkerRunner, coder_tools, resolve_workdir

API = "/api/v1"
PY = Path(sys.executable).as_posix()


class FakeModels:
    """Just enough of IModelProvider for a worker."""

    def __init__(self, model=None, providers=None):
        self.model = model
        self.providers = providers or {}

    def get_model(self, provider_id=None):
        return self.model

    def provider_config(self, provider_id):
        return self.providers.get(provider_id)

    def label(self, provider_id=None):
        return "fake-model"


def profile(**kwargs) -> AgentProfile:
    return AgentProfile(id="w1", name="Dev", role="a developer", **kwargs)


def test_workdir_guard(tmp_path):
    with pytest.raises(ValueError):
        resolve_workdir(str(Path.home()))
    with pytest.raises(ValueError):
        resolve_workdir(Path.cwd().anchor)
    assert resolve_workdir(str(tmp_path / "new-app")).is_dir()  # new project folder is created


def test_builtin_coder_writes_inside_folder_only(tmp_path):
    model = ScriptedChatModel([
        [ToolCall(id="1", name="write_file", arguments={"path": "app/main.py", "content": "print('hi')\n"}),
         ToolCall(id="2", name="write_file", arguments={"path": "../escape.txt", "content": "x"})],
        ToolCall(id="3", name="edit_file", arguments={"path": "app/main.py", "old_text": "hi", "new_text": "hello"}),
        "Created app/main.py.",
    ])
    result = asyncio.run(WorkerRunner(FakeModels(model)).run(profile(worker="coder"), "make an app", str(tmp_path)))

    assert result.ok and result.files == ["+ app/main.py"]
    assert (tmp_path / "app/main.py").read_text() == "print('hello')\n"
    assert not (tmp_path.parent / "escape.txt").exists()
    assert "outside the project folder" in model.calls[1][-1].content  # the model was told why
    assert "run_command" not in {t.name for t in coder_tools(tmp_path)}  # shell commands are off by default
    assert "run_command" in {t.name for t in coder_tools(tmp_path, allow_commands=True)}


def test_cli_worker_runs_command_template(tmp_path):
    script = "import sys,pathlib; pathlib.Path('out.txt').write_text(sys.argv[1] + ' via ' + sys.argv[2])"
    template = f'"{PY}" -c "{script}" {{task}} {{model}}'
    models = FakeModels(providers={"p1": {"type": "openai", "model": "qwen-coder", "base_url": "http://vllm:8000/v1"}})
    worker = profile(worker="cli", provider_id="p1", worker_config={"command": template})
    result = asyncio.run(WorkerRunner(models).run(worker, "build it", str(tmp_path)))
    assert result.ok and result.files == ["+ out.txt"]
    assert (tmp_path / "out.txt").read_text() == "build it via qwen-coder"


def test_claude_code_worker(tmp_path):
    fake = tmp_path.parent / f"fake_claude_{tmp_path.name}.py"
    fake.write_text(
        "import json, sys, pathlib\n"
        "task = sys.stdin.read()\n"
        "assert '--permission-mode' in sys.argv and 'acceptEdits' in sys.argv\n"
        "pathlib.Path('README.md').write_text(task)\n"
        "print(json.dumps({'type': 'result', 'is_error': False, 'result': 'Wrote README.md'}))\n"
    )
    runner = WorkerRunner(FakeModels(), claude_command=[sys.executable, str(fake)])
    result = asyncio.run(runner.run(profile(worker="claude-code"), "write a readme", str(tmp_path)))
    assert result.ok and result.output == "Wrote README.md" and result.files == ["+ README.md"]
    assert result.label == "Claude Code"


def test_team_with_worker_runs_in_project_folder(client, tmp_path):
    folder = tmp_path / "shop-api"
    template = f'"{PY}" -c "import pathlib; pathlib.Path(\'app.py\').write_text(\'app\')"'
    worker = data(client.post(f"{API}/agents", json={"name": "CLI Dev", "role": "a developer", "worker": "cli",
                                                    "worker_config": {"command": template}}))
    planner = next(a for a in data(client.get(f"{API}/agents"))["items"] if a["name"] == "Architect")
    team = data(client.post(f"{API}/teams", json={"name": "Ship It", "goal": "build", "mode": "sequential",
                                                 "member_ids": [planner["id"], worker["id"]]}))

    run = data(client.post(f"{API}/teams/{team['id']}/run", json={"task": "create the api", "workdir": str(folder)}))
    assert run["files"] == ["+ app.py"] and (folder / "app.py").exists()
    worker_step = run["steps"][-1]
    assert worker_step["agent"] == "CLI Dev" and worker_step["files"] == ["+ app.py"] and worker_step["model"].startswith("python")

    # the project remembers what its team did
    memories = data(client.get(f"{API}/memories", params={"project": "shop-api"}))["items"]
    assert memories and memories[0]["kind"] == "session" and "app.py" in memories[0]["content"]

    # a worker without a folder is skipped, not crashed
    skipped = data(client.post(f"{API}/agents/{worker['id']}/run", json={"prompt": "do it"}))
    assert "No project folder" in skipped["output"]
    assert client.post(f"{API}/agents", json={"name": "Bad", "role": "x", "worker": "rm-rf"}).status_code == 422
