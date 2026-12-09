"""The brain's answer streams word by word; tool calls split across chunks are rebuilt exactly."""

import asyncio
import json

import httpx2 as httpx  # the openai SDK in use is built on httpx2
import openai

from corewishlib.ai import Message

from secondme.application.common import progress
from secondme.infrastructure.services.streaming_models import StreamingOpenAIChatModel


def _sse(chunks):
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=body.encode())


def _chunk(delta, finish=None):
    return {"id": "c", "object": "chat.completion.chunk", "created": 0, "model": "m",
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}


def _model(chunks):
    transport = httpx.MockTransport(lambda request: _sse(chunks))
    client = openai.AsyncOpenAI(api_key="k", base_url="http://llm.test/v1",
                                http_client=openai.DefaultAsyncHttpxClient(transport=transport))
    return StreamingOpenAIChatModel("m", client=client)


def test_text_streams_as_tokens():
    events = []
    model = _model([_chunk({"role": "assistant", "content": "Merhaba"}), _chunk({"content": " dünya"}), _chunk({}, "stop")])

    async def run():
        token = progress.set_sink(events.append)
        try:
            with progress.streaming(True):
                return await model.complete([Message.user("selam")])
        finally:
            progress.reset_sink(token)

    response = asyncio.run(run())
    assert response.message.content == "Merhaba dünya" and response.stop_reason == "end_turn"
    assert [e["kind"] for e in events] == ["turn", "token", "token"]
    assert "".join(e["message"] for e in events if e["kind"] == "token") == "Merhaba dünya"


def test_tool_call_split_across_chunks():
    model = _model([
        _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                                     "function": {"name": "weather", "arguments": '{"pla'}}]}),
        _chunk({"tool_calls": [{"index": 0, "function": {"arguments": 'ce": "Bursa"}'}}]}),
        _chunk({}, "tool_calls"),
    ])

    async def run():
        token = progress.set_sink(lambda e: None)
        try:
            with progress.streaming(True):
                return await model.complete([Message.user("hava?")])
        finally:
            progress.reset_sink(token)

    response = asyncio.run(run())
    call = response.message.tool_calls[0]
    assert response.stop_reason == "tool_use" and call.name == "weather" and call.arguments == {"place": "Bursa"}


def test_silent_when_not_streaming():
    events = []
    model = _model([])  # would fail if it tried to stream
    model.client = None

    async def run():
        token = progress.set_sink(events.append)
        try:
            return progress.is_streaming()
        finally:
            progress.reset_sink(token)

    assert asyncio.run(run()) is False and events == []
