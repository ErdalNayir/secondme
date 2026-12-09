"""Chat models that stream their text as they write it (the chat shows the answer word by word).

They are drop-in subclasses of corewishlib's OpenAIChatModel / AnthropicChatModel: `complete()` returns
exactly the same ChatResponse (tool calls included), and only while `progress.streaming()` is on do the
text pieces go out as progress events ("turn" when a new model turn starts, then "token" pieces).
Everything else — checks, background runs, nested agents — calls the model silently, as before.
"""

from __future__ import annotations

import json
from typing import Any

from corewishlib.ai import AnthropicChatModel, OpenAIChatModel
from corewishlib.ai.providers.claude import _FALLBACK_BETA, PROVIDER as ANTHROPIC, _to_anthropic_messages
from corewishlib.ai.providers.openai_compatible import _STOP_REASONS, PROVIDER as OPENAI, _to_openai_messages
from corewishlib.ai.types import END_TURN, TOOL_USE, ChatResponse, Message, ToolCall, Usage

from secondme.application.common import progress


class StreamingOpenAIChatModel(OpenAIChatModel):
    async def complete(self, messages, tools=(), system=None) -> ChatResponse:
        if not progress.is_streaming():
            return await super().complete(messages, tools, system)
        params: dict[str, Any] = {"model": self.model, "messages": _to_openai_messages(messages, system), "stream": True}
        if tools:
            params["tools"] = [t.to_openai() for t in tools]
        params.update(self.request_params)
        try:
            stream = await self.client.chat.completions.create(**params, stream_options={"include_usage": True})
        except TypeError:
            stream = await self.client.chat.completions.create(**params)
        progress.emit("turn")
        text: list[str] = []
        calls: dict[int, dict] = {}
        finish, usage = None, Usage(0, 0)
        async for chunk in stream:
            if getattr(chunk, "usage", None):
                usage = Usage(input_tokens=chunk.usage.prompt_tokens or 0, output_tokens=chunk.usage.completion_tokens or 0)
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            delta = choice.delta
            if getattr(delta, "content", None):
                text.append(delta.content)
                progress.emit("token", delta.content)
            for call in getattr(delta, "tool_calls", None) or []:
                entry = calls.setdefault(call.index, {"id": "", "name": "", "arguments": ""})
                if call.id:
                    entry["id"] = call.id
                if call.function is not None:
                    entry["name"] += call.function.name or ""
                    entry["arguments"] += call.function.arguments or ""
            if choice.finish_reason:
                finish = choice.finish_reason
        tool_calls: list[ToolCall] = []
        for entry in (calls[i] for i in sorted(calls)):
            try:
                arguments = json.loads(entry["arguments"] or "{}")
                error = None if isinstance(arguments, dict) else "Tool arguments must be a JSON object"
            except json.JSONDecodeError as exc:
                arguments, error = {}, f"Tool arguments were not valid JSON: {exc}"
            tool_calls.append(ToolCall(id=entry["id"], name=entry["name"], arguments=arguments if isinstance(arguments, dict) else {},
                                       error=error))
        content = "".join(text)
        message = Message.assistant(content, tool_calls)
        native: dict[str, Any] = {"role": "assistant", "content": content or None}
        if calls:
            native["tool_calls"] = [{"id": e["id"], "type": "function", "function": {"name": e["name"], "arguments": e["arguments"]}}
                                    for e in (calls[i] for i in sorted(calls))]
        message.provider_data[OPENAI] = native
        stop_reason = TOOL_USE if tool_calls else _STOP_REASONS.get(finish, END_TURN)
        return ChatResponse(message, stop_reason, usage)


class StreamingAnthropicChatModel(AnthropicChatModel):
    async def complete(self, messages, tools=(), system=None) -> ChatResponse:
        if not progress.is_streaming():
            return await super().complete(messages, tools, system)
        params: dict[str, Any] = {"model": self.model, "max_tokens": self.max_tokens, "messages": _to_anthropic_messages(messages)}
        if system:
            params["system"] = system
        if tools:
            params["tools"] = [t.to_anthropic(strict=self.strict_tools) for t in tools]
        if self.effort:
            params["output_config"] = {"effort": self.effort}
        params.update(self.request_params)
        streamer = (self.client.beta.messages.stream(betas=[_FALLBACK_BETA], fallbacks="default", **params)
                    if self.refusal_fallback else self.client.messages.stream(**params))
        progress.emit("turn")
        async with streamer as stream:
            async for piece in stream.text_stream:
                progress.emit("token", piece)
            response = await stream.get_final_message()
        text_parts, tool_calls = [], []
        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=dict(block.input or {})))
        message = Message.assistant("".join(text_parts), tool_calls)
        message.provider_data[ANTHROPIC] = response.content
        stop_reason = END_TURN if response.stop_reason == "stop_sequence" else (response.stop_reason or END_TURN)
        usage = Usage(input_tokens=getattr(response.usage, "input_tokens", 0) or 0,
                      output_tokens=getattr(response.usage, "output_tokens", 0) or 0)
        return ChatResponse(message, stop_reason, usage)
