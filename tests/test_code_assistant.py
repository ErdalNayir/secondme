"""The VS Code extension's backend: the agent runs on the server, its file / terminal tools run in the editor."""

import asyncio
import json

import pytest

from corewishlib.ai import ScriptedChatModel, ToolCall
from corewishlib.exceptions import NotFoundException

from conftest import API
from secondme.application.code.assistant import CodeAssistant
from secondme.application.code.editor import EditorBridge
from secondme.application.common import progress
from secondme.application.common.scope import Scope, use_scope

OWNER = Scope(user_id="u1", workspace_id="w1", role="owner")


class FakeModels:
    max_iterations = 8

    def __init__(self, model):
        self.model = model

    def get_model(self, provider_id=None):
        return self.model


class FakeRuntime:
    def build_tools(self, names=None, orchestration=True, connected=None):
        return []


class FakeActivity:
    async def record(self, kind, subject, **detail):
        pass


def run_with_editor(assistant, bridge, message, answers):
    """Run a chat; a fake editor answers each editor tool call from `answers` (name -> (result, is_error))."""
    calls = []

    def sink(event):
        if event["kind"] == "editor_tool":
            calls.append((event["tool"], event["arguments"]))
            result, is_error = answers[event["tool"]]
            asyncio.get_running_loop().call_soon(bridge.answer, event["id"], result, is_error)

    async def go():
        token = progress.set_sink(sink)
        try:
            return await assistant.chat(message)
        finally:
            progress.reset_sink(token)

    with use_scope(OWNER):
        return asyncio.run(go()), calls


def test_editor_runs_the_tools_and_a_rejected_edit_reaches_the_model():
    model = ScriptedChatModel([
        ToolCall(id="1", name="read_file", arguments={"path": "app.py"}),
        ToolCall(id="2", name="edit_file", arguments={"path": "app.py", "old_text": "hi", "new_text": "hello"}),
        "The user rejected the change, so app.py is unchanged.",
    ])
    bridge = EditorBridge()
    assistant = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), bridge)
    answers = {"read_file": ("    1  print('hi')", False), "edit_file": ("The user rejected this change", True)}

    result, calls = run_with_editor(assistant, bridge, "say hello instead", answers)

    assert [name for name, _ in calls] == ["read_file", "edit_file"]
    assert calls[1][1] == {"path": "app.py", "old_text": "hi", "new_text": "hello"}
    assert "print('hi')" in model.calls[1][-1].content  # the file content came from the editor
    assert "rejected" in model.calls[2][-1].content  # the model was told the person said no
    assert result["tools_used"] == ["read_file", "edit_file"] and result["conversation_id"]


def test_only_the_chats_owner_can_answer_its_tool_calls():
    bridge = EditorBridge(timeout=5)

    async def go():
        token = progress.set_sink(lambda event: None)
        try:
            with use_scope(OWNER):
                call = asyncio.create_task(bridge.call("read_file", {"path": "a.py"}))
                await asyncio.sleep(0)
            call_id = next(iter(bridge._pending))
            with use_scope(Scope(user_id="u2", workspace_id="w1", role="owner")), pytest.raises(NotFoundException):
                bridge.answer(call_id, "stolen")
            with use_scope(OWNER):
                bridge.answer(call_id, "content")
            return await call
        finally:
            progress.reset_sink(token)

    assert asyncio.run(go()) == "content"


def test_code_chat_streams_the_answer(client, monkeypatch):
    models = client.app.state.container.models
    monkeypatch.setattr(models, "get_model", lambda provider_id=None: ScriptedChatModel(["Nothing to change."]))
    events = []
    with client.stream("POST", f"{API}/code/chat", json={"message": "check the code", "project": "C:/code/Demo",
                                                         "context": "Open file: app.py"}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    assert events[-1]["type"] == "done" and events[-1]["data"]["answer"] == "Nothing to change."


def test_unknown_tool_result_is_404(client):
    response = client.post(f"{API}/code/tool-results/nope", json={"result": "x"})
    assert response.status_code == 404
