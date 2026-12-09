"""OfflineChatModel — a rule-based ChatModel so SecondMe works without any LLM.

It implements the same `ChatModel` port as Claude/OpenAI, so every feature
(chat, skills, agents, teams) runs end-to-end — with simple, honest answers:

  1st turn: picks tools by rules — delegate to team members (ask_*), save the
            URLs in the message, run an auto-matched skill, or search knowledge.
  2nd turn: turns the tool results into a readable answer.
  No tools fit: the agent states what it would do.
"""

import json
import re
from collections.abc import Sequence
from itertools import count
from typing import Any

from corewishlib.ai import ChatResponse, Message, ToolCall
from corewishlib.ai.types import END_TURN, TOOL_USE

from secondme.application.common.text import extract_urls, truncate

OFFLINE_NOTE = "_Offline mode: rule-based answer. Add an AI provider in Settings for real reasoning._"
_ids = count(1)


class OfflineChatModel:
    async def complete(self, messages: Sequence[Message], tools: Sequence[Any] = (), system: str | None = None) -> ChatResponse:
        names = {t.name for t in tools}
        last = messages[-1]

        if last.role == "user":
            calls = self._plan(last.content, names, system or "")
            if calls:
                return ChatResponse(Message.assistant(tool_calls=calls), TOOL_USE)
            return ChatResponse(Message.assistant(self._role_answer(system or "", last.content)), END_TURN)

        # Tool results came back: summarise them.
        return ChatResponse(Message.assistant(self._summarize(messages)), END_TURN)

    # -- planning -----------------------------------------------------------

    @staticmethod
    def _plan(text: str, names: set[str], system: str) -> list[ToolCall]:
        def call(tool_name: str, **arguments) -> ToolCall:
            return ToolCall(id=f"offline_{next(_ids)}", name=tool_name, arguments=arguments)

        delegates = sorted(n for n in names if n.startswith("ask_"))
        if delegates:
            return [call(n, instruction=text) for n in delegates]
        remember = re.match(r"^\s*(?:please\s+)?remember(?:\s+that)?[:,]?\s+(.+)", text, re.IGNORECASE | re.DOTALL)
        if remember and "remember" in names:
            return [call("remember", content=remember.group(1).strip())]
        urls = extract_urls(text)
        if urls and "save_url" in names:
            return [call("save_url", url=u) for u in urls[:5]]
        skill = re.search(r"\[auto-skill: (.+?)\]", system)
        if skill and "run_skill" in names:
            return [call("run_skill", name=skill.group(1), input=text)]
        if "search_knowledge" in names:
            query = re.sub(r"^(team goal|task):.*$", "", text, flags=re.IGNORECASE | re.MULTILINE).strip() or text
            return [call("search_knowledge", query=truncate(query, 200))]
        return []

    # -- answers ------------------------------------------------------------

    @staticmethod
    def _role_answer(system: str, text: str) -> str:
        skill = re.match(r"You are executing the skill '(.+?)'", system)
        if skill:
            return f"[{skill.group(1)} · offline] Prepared the skill for: “{truncate(text, 160)}”.\n\n{OFFLINE_NOTE}"
        agent = re.match(r"You are (.+?), (.+?)\.", system)
        who = f"{agent.group(1)} ({agent.group(2)})" if agent else "Assistant"
        return f"[{who} · offline] I would work on: “{truncate(text, 160)}”."

    def _summarize(self, messages: Sequence[Message]) -> str:
        # The tool results answer the last assistant turn's tool calls.
        assistant = next(m for m in reversed(messages) if m.role == "assistant")
        results = {m.tool_call_id: m for m in messages if m.role == "tool"}
        parts: list[str] = []
        for tool_call in assistant.tool_calls:
            result = results.get(tool_call.id)
            if result is None:
                continue
            parts.append(self._describe(tool_call, result))
        return "\n\n".join(parts + [OFFLINE_NOTE])

    @staticmethod
    def _describe(tool_call: ToolCall, result: Message) -> str:
        if result.is_error:
            return f"⚠️ {tool_call.name} failed: {result.content}"
        try:
            data = json.loads(result.content)
        except (json.JSONDecodeError, TypeError):
            data = result.content
        if tool_call.name == "search_knowledge":
            if not data:
                return "I found nothing in your knowledge base for that yet. Save some URLs or notes first."
            lines = [f"- **{d['title']}** {d.get('url') or ''} — {truncate(d.get('summary') or '', 140)} "
                     f"`{', '.join(d.get('tags') or [])}`" for d in data]
            return "From your knowledge base:\n" + "\n".join(lines)
        if tool_call.name == "remember" and isinstance(data, dict):
            return "Remembered." if data.get("saved") else "Updated an existing memory."
        if tool_call.name == "recall":
            if not data:
                return "No matching memories."
            return "From memory:\n" + "\n".join(f"- [{d['project']}] {truncate(d['content'], 200)}" for d in data)
        if tool_call.name == "save_url" and isinstance(data, dict):
            verb = "Already knew" if data.get("already_known") else "Saved"
            return f"{verb}: **{data.get('title')}** — tags: {', '.join(data.get('tags') or [])}"
        if tool_call.name.startswith("ask_"):
            return f"**{tool_call.name[4:]}** → {truncate(str(data), 600)}"
        if tool_call.name == "run_skill":
            return f"Ran skill **{tool_call.arguments.get('name')}**:\n{truncate(str(data), 1200)}"
        return f"{tool_call.name}: {truncate(result.content, 800)}"
