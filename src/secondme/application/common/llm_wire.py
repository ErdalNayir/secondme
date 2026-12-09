"""JSON wire format for corewishlib.ai chat calls — used by the LLM proxy.

A runner's built-in coder sends its conversation + tool schemas to the server; the
server runs the workspace's model (with the workspace's API key) and returns the reply.
Provider-native data (e.g. Claude thinking blocks) is kept, so tool loops replay correctly.
"""

from __future__ import annotations

from typing import Any

from corewishlib.ai import ChatResponse, Message, ToolCall, Usage


def _jsonable(value: Any) -> Any:
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        return dump(exclude_none=True, mode="json")
    if isinstance(value, list | tuple):
        return [_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    return value


def message_to_wire(message: Message) -> dict:
    return {
        "role": message.role, "content": message.content,
        "tool_calls": [{"id": c.id, "name": c.name, "arguments": c.arguments, "error": c.error} for c in message.tool_calls],
        "tool_call_id": message.tool_call_id, "is_error": message.is_error,
        "provider_data": _jsonable(message.provider_data),
    }


def message_from_wire(data: dict) -> Message:
    return Message(
        role=data["role"], content=data.get("content") or "",
        tool_calls=[ToolCall(id=c["id"], name=c["name"], arguments=c.get("arguments") or {}, error=c.get("error"))
                    for c in data.get("tool_calls") or []],
        tool_call_id=data.get("tool_call_id"), is_error=bool(data.get("is_error")),
        provider_data=data.get("provider_data") or {},
    )


class ToolSpec:
    """A tool's schema without its function (the function runs on the runner)."""

    def __init__(self, name: str, description: str, parameters: dict):
        self.name, self.description, self.parameters = name, description, parameters

    def to_anthropic(self, strict: bool = False) -> dict:
        definition = {"name": self.name, "description": self.description, "input_schema": self.parameters}
        if strict:
            definition["strict"] = True
        return definition

    def to_openai(self) -> dict:
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                                                 "parameters": self.parameters}}


def tool_to_wire(tool) -> dict:
    return {"name": tool.name, "description": tool.description, "parameters": tool.parameters}


def tool_from_wire(data: dict) -> ToolSpec:
    return ToolSpec(data["name"], data.get("description", ""), data.get("parameters") or {"type": "object", "properties": {}})


def response_to_wire(response: ChatResponse) -> dict:
    return {"message": message_to_wire(response.message), "stop_reason": response.stop_reason,
            "usage": {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}}


def response_from_wire(data: dict) -> ChatResponse:
    usage = data.get("usage") or {}
    return ChatResponse(message_from_wire(data["message"]), data.get("stop_reason") or "end_turn",
                        Usage(usage.get("input_tokens", 0), usage.get("output_tokens", 0)))
