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

from secondme.application.common import model_options, progress


class StreamingOpenAIChatModel(OpenAIChatModel):
    _efforts: list[str] | None = None  # the reasoning levels this model has, once an error listed them

    async def complete(self, messages, tools=(), system=None) -> ChatResponse:
        if not progress.is_streaming():
            return await super().complete(messages, tools, system)
        converted = _to_openai_messages(messages, system)
        _add_images(messages, converted, _openai_image)
        params: dict[str, Any] = {"model": self.model, "messages": converted, "stream": True}
        if tools:
            params["tools"] = [t.to_openai() for t in tools]
        if model_options.effort():  # reasoning models (gpt-5, o-series, Qwen...): the picked level, or the closest one it has
            params["reasoning_effort"] = model_options.closest(model_options.effort(), self._efforts)
        params.update(self.request_params)
        stream = await self._open(params)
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

    async def _open(self, params: dict):
        import openai

        try:
            try:
                return await self.client.chat.completions.create(**params, stream_options={"include_usage": True})
            except TypeError:
                return await self.client.chat.completions.create(**params)
        except openai.BadRequestError as exc:
            if "reasoning_effort" not in params:
                raise
            # The error usually lists the levels the model has, e.g. ('xhigh', 'high', 'low', 'off'): use the closest
            # one (and remember them); no list = the model has no reasoning levels.
            levels = model_options.levels_in(str(exc))
            if levels and params["reasoning_effort"] not in levels:
                self._efforts = levels
                return await self._open({**params, "reasoning_effort": model_options.closest(params["reasoning_effort"], levels)})
            return await self._open({k: v for k, v in params.items() if k != "reasoning_effort"})


class StreamingAnthropicChatModel(AnthropicChatModel):
    async def complete(self, messages, tools=(), system=None) -> ChatResponse:
        if not progress.is_streaming():
            return await super().complete(messages, tools, system)
        converted = _to_anthropic_messages(messages)
        _add_images(messages, converted, _anthropic_image)
        params: dict[str, Any] = {"model": self.model, "max_tokens": self.max_tokens, "messages": converted}
        if system:
            params["system"] = system
        if tools:
            params["tools"] = [t.to_anthropic(strict=self.strict_tools) for t in tools]
        picked = model_options.effort()
        effort = ("low" if picked == "off" else picked) or self.effort  # current Claude models can't turn thinking off
        if effort:
            params["output_config"] = {"effort": effort}
        if picked and picked != "off":  # picked by the person: let the model think (adaptive) at that depth
            params["thinking"] = {"type": "adaptive"}
        params.update(self.request_params)
        progress.emit("turn")
        response = await self._stream(params)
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

    async def _stream(self, params: dict):
        import anthropic

        streamer = (self.client.beta.messages.stream(betas=[_FALLBACK_BETA], fallbacks="default", **params)
                    if self.refusal_fallback else self.client.messages.stream(**params))
        try:
            async with streamer as stream:
                async for piece in stream.text_stream:
                    progress.emit("token", piece)
                return await stream.get_final_message()
        except anthropic.BadRequestError:
            if "thinking" not in params:
                raise
            # an older model or a gateway without adaptive thinking / effort: ask again without them
            params = {k: v for k, v in params.items() if k not in ("thinking", "output_config")}
            return await self._stream(params)


def _add_images(messages, converted: list[dict], to_block) -> None:
    """Images sent with user messages -> content blocks of their converted turn (plain user turns keep their order)."""
    plain = [c for c in converted if c["role"] == "user" and isinstance(c["content"], str)]
    users = [m for m in messages if m.role == "user"]
    for message, entry in zip(users, plain, strict=False):
        images = model_options.images_of(message)
        if images:
            entry["content"] = [to_block(i) for i in images] + [{"type": "text", "text": entry["content"] or "See the image."}]


def _anthropic_image(image: dict) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": image["media_type"], "data": image["data"]}}


def _openai_image(image: dict) -> dict:
    return {"type": "image_url", "image_url": {"url": f"data:{image['media_type']};base64,{image['data']}"}}
