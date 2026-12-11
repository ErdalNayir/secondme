"""Workers: folder sandbox, built-in coder, CLI worker, Claude Code worker, team runs in a project folder."""

import asyncio
import sys
from pathlib import Path

import pytest

from corewishlib.ai import ScriptedChatModel, ToolCall, ToolError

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


def test_thinker_member_writes_code_into_project_folder(client, tmp_path, monkeypatch):
    """A team member that is not a worker still gets the folder's file tools (and no chat step limit)."""
    folder = tmp_path / "hello-service"
    models = client.app.state.container.models
    script = ScriptedChatModel([
        ToolCall(id="1", name="write_file", arguments={"path": "pom.xml", "content": "<project/>"}),
        ToolCall(id="2", name="write_file", arguments={"path": "src/App.java", "content": "class App {}"}),
        "Wrote pom.xml and src/App.java.",
    ])
    monkeypatch.setattr(models, "get_model", lambda provider_id=None: script)
    coder = data(client.post(f"{API}/agents", json={"name": "Code Generator", "role": "writes Spring Boot code",
                                                   "tools": ["list_files", "read_file", "run_python"]}))
    team = data(client.post(f"{API}/teams", json={"name": "Spring Init", "goal": "build", "mode": "sequential",
                                                 "member_ids": [coder["id"]]}))

    run = data(client.post(f"{API}/teams/{team['id']}/run", json={"task": "create the app", "workdir": str(folder)}))
    assert (folder / "pom.xml").read_text() == "<project/>" and (folder / "src/App.java").exists()
    assert run["steps"][0]["files"] == ["+ pom.xml", "+ src/App.java"]


def test_team_without_folder_writes_to_its_default_folder(client, monkeypatch):
    """No project folder given: the team writes into SecondMe Projects/<team> and can't propose tools mid-run."""
    container = client.app.state.container
    script = ScriptedChatModel([
        ToolCall(id="1", name="create_tool", arguments={"name": "scaffold", "description": "x", "code": "def run(): 1"}),
        ToolCall(id="2", name="write_file", arguments={"path": "pom.xml", "content": "<project/>"}),
        "Wrote pom.xml.",
    ])
    monkeypatch.setattr(container.models, "get_model", lambda provider_id=None: script)
    scaffolder = data(client.post(f"{API}/agents", json={"name": "Scaffolder", "role": "creates projects",
                                                        "tools": ["run_python", "create_tool"]}))
    team = data(client.post(f"{API}/teams", json={"name": "Default Folder Team", "goal": "build", "mode": "sequential",
                                                 "member_ids": [scaffolder["id"]]}))

    run = data(client.post(f"{API}/teams/{team['id']}/run", json={"task": "create the app"}))
    folder = Path(container.workers.default_workdir("Default Folder Team"))
    assert run["workdir"] == str(folder) and (folder / "pom.xml").read_text() == "<project/>"
    assert "not found" in script.calls[1][-1].content.lower() or "unknown" in script.calls[1][-1].content.lower()


def test_coder_tools_delete_and_rename_inside_the_folder_only(tmp_path):
    (tmp_path / "old.txt").write_text("x")
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "a.o").write_text("x")
    tools = {t.name: t for t in coder_tools(tmp_path)}
    assert tools["rename_file"].func(path="old.txt", new_path="docs/new.txt") == "moved old.txt -> docs/new.txt"
    assert (tmp_path / "docs" / "new.txt").exists() and not (tmp_path / "old.txt").exists()
    tools["delete_file"].func(path="build")
    assert not (tmp_path / "build").exists()
    for bad in (".", "../x"):
        with pytest.raises(ToolError):
            tools["delete_file"].func(path=bad)
