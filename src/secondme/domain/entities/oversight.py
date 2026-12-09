"""Oversight: the audit log (who changed what) and notifications (alarms for a person).

Both are written with explicit workspace/user ids, because some events have no request
scope (a failed sign-in, a background job finishing).
"""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

OUTCOMES = ("ok", "denied", "failed")
LEVELS = ("info", "success", "warning", "error")


@dataclass(slots=True)
class AuditEvent:
    id: str
    action: str  # e.g. save_provider, connection_added, login_failed, git_push
    target: str = ""  # what it was done to (name / id)
    outcome: str = "ok"  # ok | denied | failed
    detail: dict = field(default_factory=dict)  # never secrets: keys/tokens/passwords are redacted
    actor_id: str = ""
    actor_email: str = ""
    ip: str = ""
    workspace_id: str = ""
    created_at: datetime = field(default_factory=utc_now_naive)


@dataclass(slots=True)
class Notification:
    id: str
    user_id: str  # the person who sees it
    level: str = "info"  # info | success | warning | error
    title: str = ""
    body: str = ""
    link: str = ""  # UI route, e.g. "#/settings"
    workspace_id: str = ""
    created_at: datetime = field(default_factory=utc_now_naive)
    read_at: datetime | None = None
