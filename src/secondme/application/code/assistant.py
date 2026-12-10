"""CodeAssistant - the agent behind the VS Code extension: it reads, edits and tests the person's project
through the editor tools, and uses SecondMe's memory and knowledge for their conventions."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from corewishlib.ai import Agent, Message

from secondme.application.activity.log import ActivityLog
from secondme.application.brain.runtime import PROJECT_MAX_STEPS, BrainRuntime
from secondme.application.code.editor import EditorBridge, editor_tools
from secondme.application.common import progress
from secondme.application.common.interfaces import IModelProvider
from secondme.application.common.scope import current_scope
from secondme.application.common.text import truncate
from secondme.application.memory.service import MemoryService, project_name
from secondme.application.memory.use_cases import render_context

# SecondMe tools the coding agent may use besides the editor tools.
BRAIN_TOOLS = ["search_knowledge", "recall", "remember", "web_search", "read_url"]

CODE_PROMPT = """You are SecondMe Code, a coding assistant working inside the user's VS Code on the project "{project}".

How to work:
- Look before you change: list_files, search and read_file. Never guess what a file contains.
- Change code with edit_file (old_text copied exactly from read_file, unique in the file) or write_file for new files.
  The user sees every change as a diff and may reject it: then ask what they want instead, don't repeat it.
- After changing code, check it: get_diagnostics, and run_command for the tests or build when the project has them.
  Fix what fails.
- Keep changes small and in the project's existing style. Don't touch unrelated code.
- Questions about the code: answer from the files you read and name them (path:line).
- Use recall / search_knowledge for the user's conventions and saved libraries. Call remember (project="{project}")
  when the user states a convention or a decision is made.
- Finish with a short summary: the files you changed and anything left to do.
Be concise."""


class CodeAssistant:
    def __init__(self, runtime: BrainRuntime, models: IModelProvider, memory: MemoryService,
                 activity: ActivityLog, bridge: EditorBridge):
        self._runtime = runtime
        self._models = models
        self._memory = memory
        self._activity = activity
        self._bridge = bridge
        self._conversations: dict[str, list[Message]] = {}  # per app session, like the brain chat

    async def chat(self, message: str, conversation_id: str | None = None, project: str = "",
                   context: str = "") -> dict:
        conversation_id = conversation_id or str(uuid4())
        scope = current_scope()
        key = f"{scope.workspace_id}:{scope.user_id}:{conversation_id}"  # never share a chat across users
        history = self._conversations.get(key, [])
        project = project_name(project)

        parts = [CODE_PROMPT.format(project=project or "the open folder"),
                 f"Now: {datetime.now().strftime('%Y-%m-%d %H:%M')}."]
        if project and not history:  # the project's memories, once per conversation
            briefing = render_context(await self._memory.project_context(project, message), max_chars=3000)
            parts.append(f"What SecondMe knows about this project and the user:\n{briefing}")
        if context:
            parts.append(f"The editor right now (open file, selection, errors):\n{context}")

        tools = editor_tools(self._bridge) + self._runtime.build_tools(BRAIN_TOOLS, orchestration=False)
        agent = Agent(model=self._models.get_model(None), tools=tools, system_prompt="\n\n".join(parts),
                      max_iterations=max(self._models.max_iterations, PROJECT_MAX_STEPS), name="code")
        progress.emit("thinking", "Working on it")
        with progress.streaming(True):
            result = await agent.run(message, messages=history)

        messages = result.messages
        if len(messages) > 80 and messages[-80].role == "user":  # trim only on a user turn (keeps tool pairs)
            messages = messages[-80:]
        self._conversations[key] = messages
        tools_used = [e.name for e in result.tool_executions]
        await self._activity.record("code_chat", message, project=project, tools=tools_used,
                                    answer=truncate(result.output, 1000))
        return {
            "conversation_id": conversation_id,
            "answer": result.output or "(no answer)",
            "tools_used": tools_used,
            "completed": result.completed,
        }
