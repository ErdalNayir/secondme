"""Activity written by clients (Claude Code hooks): session starts and prompts."""

from dataclasses import dataclass, field

from corewishlib.cqrs import Command
from corewishlib.validation import Validator

from secondme.application.activity.log import ActivityLog

CLIENT_KINDS = ("prompt", "session_start", "session_end")


@dataclass(slots=True)
class RecordActivityCommand(Command):
    kind: str
    subject: str
    detail: dict = field(default_factory=dict)


class RecordActivityCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("kind", lambda c: c.kind).is_in(CLIENT_KINDS)
        self.rule_for("subject", lambda c: c.subject).max_length(2000)


class RecordActivityHandler:
    def __init__(self, activity: ActivityLog):
        self._activity = activity

    async def handle(self, command: RecordActivityCommand) -> bool:
        detail = {k: v for k, v in command.detail.items() if k in ("project", "source", "cwd")}
        await self._activity.record(command.kind, command.subject[:500], **detail)
        return True
