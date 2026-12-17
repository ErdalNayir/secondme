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


class RecordingModel:
    """Answers every call; remembers the tools, messages and system prompt it was given."""

    def __init__(self, answer="Done.", summary="SUMMARY: edited app.py"):
        self.answer, self.summary = answer, summary
        self.calls = []

    async def complete(self, messages, tools=(), system=None):
        from corewishlib.ai import Message
        from corewishlib.ai.types import END_TURN, ChatResponse, Usage

        self.calls.append({"tools": [t.name for t in tools], "messages": list(messages), "system": system or ""})
        text = self.summary if "summarize" in (system or "") else self.answer
        return ChatResponse(Message.assistant(text), END_TURN, Usage(0, 0))


def chat(assistant, **kwargs):
    async def go():
        token = progress.set_sink(lambda event: None)
        try:
            return await assistant.chat(**kwargs)
        finally:
            progress.reset_sink(token)

    with use_scope(OWNER):
        return asyncio.run(go())


def test_plan_mode_can_only_look():
    model = RecordingModel("1. Change app.py ...")
    assistant = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), EditorBridge())
    result = chat(assistant, message="add logging", mode="plan")
    tools = set(model.calls[0]["tools"])
    assert {"read_file", "search", "list_files"} <= tools
    assert not tools & {"edit_file", "write_file", "run_command"}
    assert "PLAN MODE" in model.calls[0]["system"] and result["mode"] == "plan"


def test_images_go_with_the_message_and_long_chats_are_compacted():
    model = RecordingModel()
    assistant = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), EditorBridge(), compact_at=1000)
    image = {"media_type": "image/png", "data": "aGVsbG8="}
    first = chat(assistant, message="what is wrong in this screenshot?", images=[image])
    sent = model.calls[0]["messages"][-1]
    assert sent.provider_data["images"] == [image] and first["context_tokens"] >= 1500  # a picture counts

    second = chat(assistant, message="now fix it", conversation_id=first["conversation_id"])
    summary_call, answer_call = model.calls[1], model.calls[2]
    assert "summarize" in summary_call["system"] and "1 image(s) attached" in summary_call["messages"][0].content
    assert "SUMMARY: edited app.py" in answer_call["messages"][0].content  # the old turns were replaced
    assert second["context_tokens"] < first["context_tokens"]


def test_streaming_models_send_images_and_reasoning_effort():
    from types import SimpleNamespace as NS

    import httpx
    import openai

    from corewishlib.ai import Message

    from secondme.application.common import model_options
    from secondme.infrastructure.services.streaming_models import StreamingOpenAIChatModel

    sent = []

    async def create(**params):
        sent.append(params)
        if "reasoning_effort" in params:  # a model without reasoning levels
            raise openai.BadRequestError("unknown parameter", response=httpx.Response(400, request=httpx.Request("POST", "http://x")),
                                         body=None)

        async def chunks():
            yield NS(usage=None, choices=[NS(delta=NS(content="Hi", tool_calls=None), finish_reason="stop")])
        return chunks()

    model = StreamingOpenAIChatModel("m", client=NS(chat=NS(completions=NS(create=create))))
    message = model_options.attach_images(Message.user("look"), [{"media_type": "image/png", "data": "QUJD"}])

    async def go():
        token = progress.set_sink(lambda event: None)
        try:
            with progress.streaming(True), model_options.reasoning("max"):
                return await model.complete([message])
        finally:
            progress.reset_sink(token)

    response = asyncio.run(go())
    assert response.message.content == "Hi"
    assert sent[0]["reasoning_effort"] == "max" and "reasoning_effort" not in sent[1]  # asked again without it
    content = sent[1]["messages"][0]["content"]
    assert content[0] == {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}}
    assert content[1] == {"type": "text", "text": "look"}


def test_reasoning_level_falls_back_to_the_closest_one_the_model_has():
    from types import SimpleNamespace as NS

    import httpx
    import openai

    from corewishlib.ai import Message

    from secondme.application.common import model_options
    from secondme.infrastructure.services.streaming_models import StreamingOpenAIChatModel

    sent = []

    async def create(**params):  # like Qwen: only off / low / high / xhigh
        sent.append(params.get("reasoning_effort"))
        if params.get("reasoning_effort") not in ("xhigh", "high", "low", "off"):
            raise openai.BadRequestError("reasoning_effort must be one of ('xhigh', 'high', 'low', 'off')",
                                         response=httpx.Response(400, request=httpx.Request("POST", "http://x")), body=None)

        async def chunks():
            yield NS(usage=None, choices=[NS(delta=NS(content="ok", tool_calls=None), finish_reason="stop")])
        return chunks()

    model = StreamingOpenAIChatModel("qwen", client=NS(chat=NS(completions=NS(create=create))))

    async def ask(level):
        token = progress.set_sink(lambda event: None)
        try:
            with progress.streaming(True), model_options.reasoning(level):
                return await model.complete([Message.user("hi")])
        finally:
            progress.reset_sink(token)

    asyncio.run(ask("medium"))
    asyncio.run(ask("max"))
    assert sent == ["medium", "high", "xhigh"]  # medium -> high once; afterwards max goes straight to xhigh
    assert model_options.closest("off", ["low", "high"]) == "low"


def test_subagents_run_in_parallel_and_only_look():
    from corewishlib.ai import Message
    from corewishlib.ai.types import END_TURN, ChatResponse, Usage

    from secondme.application.brain.subagents import subagent_tool

    running, peak = [0], [0]

    class SlowModel:
        async def complete(self, messages, tools=(), system=None):
            running[0] += 1
            peak[0] = max(peak[0], running[0])
            await asyncio.sleep(0.05)
            running[0] -= 1
            return ChatResponse(Message.assistant(f"report on {messages[0].content}"), END_TURN, Usage(0, 0))

    events = []
    tool = subagent_tool(FakeModels(SlowModel()), lambda: [])
    schema = tool.to_openai()["function"]["parameters"]["properties"]["tasks"]
    assert schema["type"] == "array"

    async def go():
        token = progress.set_sink(events.append)
        try:
            return await tool.func(tasks=["find the auth code", "check the latest FastAPI release", " "])
        finally:
            progress.reset_sink(token)

    report = asyncio.run(go())
    assert peak[0] == 2  # both worked at the same time
    assert "## Sub-agent 1: find the auth code\nreport on find the auth code" in report
    assert "Sub-agent 2: check the latest FastAPI release" in report
    assert [e["kind"] for e in events].count("tool_start") == 2


def test_coding_chat_has_delete_rename_and_subagents_but_plan_mode_cannot_change():
    model = RecordingModel()
    assistant = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), EditorBridge())
    chat(assistant, message="clean up")
    chat(assistant, message="plan it", mode="plan")
    normal, plan = set(model.calls[0]["tools"]), set(model.calls[1]["tools"])
    assert {"delete_file", "rename_file", "run_subagents"} <= normal
    assert "run_subagents" in plan and not plan & {"delete_file", "rename_file", "edit_file"}


def test_brain_chat_can_run_subagents(client):
    runtime = client.app.state.container.runtime
    names = {t.name for t in runtime.build_tools()}
    assert "run_subagents" in names
    assert "run_subagents" not in {t.name for t in runtime.build_tools(orchestration=False)}  # skills, teams, helpers


def test_a_message_sent_while_working_joins_the_running_task():
    from corewishlib.ai import Message
    from corewishlib.ai.types import END_TURN, ChatResponse, Usage
    from corewishlib.exceptions import ConflictException

    seen = []

    class Model:
        async def complete(self, messages, tools=(), system=None):
            seen.append([m.content for m in messages])
            if len(seen) == 1:  # the user types while the first step runs
                assistant.add_message("c1", "also add a test")
            return ChatResponse(Message.assistant(f"answer {len(seen)}"), END_TURN, Usage(0, 0))

    assistant = CodeAssistant(FakeRuntime(), FakeModels(Model()), None, FakeActivity(), EditorBridge())
    result = chat(assistant, message="fix the bug", conversation_id="c1")
    assert len(seen) == 2 and "also add a test" in seen[1][-1]  # it carried on with the new message
    assert result["answer"] == "answer 2"
    with use_scope(OWNER), pytest.raises(ConflictException):  # not working any more: send it normally
        assistant.add_message("c1", "late")


def test_background_command_tools_exist_and_plan_mode_cannot_start_them():
    model = RecordingModel()
    assistant = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), EditorBridge())
    chat(assistant, message="build the image")
    chat(assistant, message="plan", mode="plan")
    assert {"run_command", "command_output", "stop_command"} <= set(model.calls[0]["tools"])
    assert not {"run_command", "stop_command"} & set(model.calls[1]["tools"])


def test_chats_are_saved_and_can_be_opened_and_continued(tmp_path):
    from secondme.infrastructure.services.code_chat_store import FileCodeChatStore

    store = FileCodeChatStore(tmp_path)
    model = ScriptedChatModel([
        ToolCall(id="1", name="edit_file", arguments={"path": "app.py", "old_text": "hi", "new_text": "hello"}),
        ToolCall(id="2", name="run_command", arguments={"command": "pytest"}),
        "Changed app.py, tests pass.",
        "Yes, app.py says hello now.",
    ])
    bridge = EditorBridge()
    assistant = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), bridge, chats=store)
    image = {"media_type": "image/png", "data": "aGVsbG8="}

    def sink(event):
        if event["kind"] == "editor_tool":
            result = "exit 0\n3 passed" if event["tool"] == "run_command" else "edited app.py"
            asyncio.get_running_loop().call_soon(bridge.answer, event["id"], result, False)

    async def go(**kwargs):
        token = progress.set_sink(sink)
        try:
            return await assistant.chat(**kwargs)
        finally:
            progress.reset_sink(token)

    with use_scope(OWNER):
        first = asyncio.run(go(message="say hello in app.py", images=[image]))
        chat_id = first["conversation_id"]
        saved = store.list()
        assert saved[0]["id"] == chat_id and saved[0]["title"] == "say hello in app.py"
        assert "aGVsbG8=" not in json.dumps(store.get(chat_id))  # pictures are not saved

        opened = assistant.open_chat(chat_id)
        kinds = [item["type"] for item in opened["items"]]
        assert kinds == ["user", "diff", "command", "answer"]
        assert opened["items"][0]["text"].endswith("[1 image(s)]")
        assert opened["items"][1]["lines"] == [["-", "hi"], ["+", "hello"]]
        assert opened["items"][2] == {"type": "command", "command": "pytest", "output": "3 passed", "code": 0}

        restarted = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), bridge, chats=store)
        assistant = restarted  # the go() helper uses it: the chat continues after a restart
        asyncio.run(go(message="does it say hello?", conversation_id=chat_id))
        items = [i["type"] for i in restarted.open_chat(chat_id)["items"]]
        assert items == ["user", "diff", "command", "answer", "user", "answer"]  # the old turns were kept

        assert restarted.delete_chat(chat_id) == {"id": chat_id} and store.list() == []
        with pytest.raises(NotFoundException):
            restarted.open_chat(chat_id)


def test_chat_store_is_per_user_and_refuses_bad_ids(tmp_path):
    from secondme.infrastructure.services.code_chat_store import FileCodeChatStore

    store = FileCodeChatStore(tmp_path)
    with use_scope(OWNER):
        store.save({"id": "c1", "title": "mine", "messages": []})
        assert store.get("../../c1") is None and not store.delete("..")
        with pytest.raises(ValueError):
            store.save({"id": "../x", "messages": []})
    with use_scope(Scope(user_id="u2", workspace_id="w1", role="owner")):
        assert store.list() == [] and store.get("c1") is None


def test_history_endpoints(client):
    assert client.get(f"{API}/code/conversations").status_code == 200
    assert client.get(f"{API}/code/conversations/nope").status_code == 404
    assert client.delete(f"{API}/code/conversations/nope").status_code == 404
    bad = client.post(f"{API}/code/chat", json={"message": "hi", "conversation_id": "../x"})
    assert bad.status_code == 422


def test_out_of_steps_reports_progress_instead_of_no_answer():
    from corewishlib.ai import Message
    from corewishlib.ai.types import END_TURN, TOOL_USE, ChatResponse, Usage

    class Busy:  # keeps reading files until it is asked for a report
        async def complete(self, messages, tools=(), system=None):
            if "(Step limit reached)" in (messages[-1].content or ""):
                return ChatResponse(Message.assistant("Read app.py so far; next: fix the bug."), END_TURN, Usage(0, 0))
            call = ToolCall(id=f"r{len(messages)}", name="read_file", arguments={"path": "app.py"})
            return ChatResponse(Message.assistant("", tool_calls=[call]), TOOL_USE, Usage(0, 0))

    bridge = EditorBridge()
    assistant = CodeAssistant(FakeRuntime(), FakeModels(Busy()), None, FakeActivity(), bridge, max_steps=3)
    assistant._models.max_iterations = 1
    result, calls = run_with_editor(assistant, bridge, "fix the bug", {"read_file": ("print('hi')", False)})
    assert result["answer"] == "Read app.py so far; next: fix the bug." and len(calls) == 3


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class FakeImages:
    def __init__(self, data=PNG):
        self.data, self.prompts = data, []

    def available(self):
        return True

    async def generate(self, prompt, size="1024x1024"):
        self.prompts.append((prompt, size))
        return self.data


def test_brain_creates_pictures_and_saves_them_in_the_users_files(client, monkeypatch):
    runtime = client.app.state.container.runtime
    monkeypatch.setattr(runtime, "images", FakeImages())
    monkeypatch.setattr(runtime, "audit", None)
    create_image = next(t for t in runtime.build_tools(["create_image"]))
    with use_scope(OWNER):
        result = asyncio.run(create_image.func(prompt="A red fox in the snow"))
        picture = result["files"][0]
        assert picture["kind"] == "image" and picture["name"].startswith("image_a_red_fox_in_the_snow")
        assert runtime.code_runner.path("w1", "u1", picture["name"]).read_bytes() == PNG

    monkeypatch.setattr(runtime, "images", None)
    from corewishlib.ai import ToolError
    with use_scope(OWNER), pytest.raises(ToolError, match="Image model"):
        asyncio.run(create_image.func(prompt="x"))


def test_code_chat_creates_a_picture_and_the_editor_saves_it():
    model = ScriptedChatModel([
        ToolCall(id="1", name="create_image", arguments={"prompt": "A minimal fox logo", "path": "assets/logo.jpg"}),
        "Saved the logo as assets/logo.png.",
    ])
    bridge = EditorBridge()
    images = FakeImages()
    assistant = CodeAssistant(FakeRuntime(), FakeModels(model), None, FakeActivity(), bridge, images=images)
    result, calls = run_with_editor(assistant, bridge, "make a logo", {"save_image": ("saved the picture", False)})
    name, args = calls[0]
    assert name == "save_image" and args["path"] == "assets/logo.png"  # the real type's extension
    assert args["media_type"] == "image/png" and images.prompts == [("A minimal fox logo", "1024x1024")]
    assert result["answer"] == "Saved the logo as assets/logo.png."

    plan = RecordingModel()
    planner = CodeAssistant(FakeRuntime(), FakeModels(plan), None, FakeActivity(), EditorBridge(), images=images)
    chat(planner, message="plan a logo", mode="plan")
    assert "create_image" not in plan.calls[0]["tools"]  # plan mode only looks


def test_image_generator_reads_base64_and_retries_without_the_size(monkeypatch):
    import base64
    from types import SimpleNamespace as NS

    import httpx
    import openai

    from secondme.infrastructure.services.image_generator import OpenAICompatibleImageGenerator

    class Store:
        def get(self):
            return {"providers": [{"id": "p", "type": "openai", "base_url": "http://x/v1", "api_key": "k"}],
                    "image_provider_id": "p", "image_model": "flux"}

    sent = []

    async def generate(**params):
        sent.append(params)
        if "size" in params:
            raise openai.BadRequestError("bad size", response=httpx.Response(400, request=httpx.Request("POST", "http://x")),
                                         body=None)
        return NS(data=[NS(b64_json=base64.b64encode(PNG).decode(), url=None)])

    generator = OpenAICompatibleImageGenerator(Store())
    monkeypatch.setattr(generator, "_client", lambda provider: NS(images=NS(generate=generate)))
    assert generator.available() and asyncio.run(generator.generate("fox", "1536x1024")) == PNG
    assert sent[0]["size"] == "1536x1024" and "size" not in sent[1]


def test_web_search_query_is_written_by_the_model_also_for_the_first_message(client, monkeypatch):
    runtime = client.app.state.container.runtime

    class Online:
        is_online = True

        def __init__(self, answer):
            self.model = ScriptedChatModel([answer])

        def get_model(self, provider_id=None):
            return self.model

    message = "hi, could you please tell me what the newest features in python 3.14 are? thanks a lot"
    monkeypatch.setattr(runtime, "_models", Online("python 3.14 new features"))
    assert asyncio.run(runtime._search_query(message, [])) == "python 3.14 new features"
    monkeypatch.setattr(runtime, "_models", Online("NONE"))
    assert asyncio.run(runtime._search_query("thanks!", [])) == ""
