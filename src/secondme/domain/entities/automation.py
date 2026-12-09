"""Automation: watches (alarms for new mail / work items) and custom tools people add without code."""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

WATCH_KINDS = ("gmail", "outlook", "devops_work_items", "github_issues", "youtube_channel")
TOOL_KINDS = ("python", "http", "mcp")


@dataclass(slots=True)
class Watch:
    """'Tell me when ...': checked in the background; new matches become notifications."""

    id: str
    kind: str  # gmail | outlook | devops_work_items | github_issues
    label: str  # shown in the alarm, e.g. "Mail from the bank"
    query: str = ""  # gmail / outlook search, repo (owner/name) for github, project for devops
    connection: str = ""  # connection name ("" = the default one)
    active: bool = True
    seen_ids: list[str] = field(default_factory=list)  # items already reported (last 300)
    last_checked_at: datetime | None = None
    last_error: str = ""
    hits: int = 0
    created_at: datetime = field(default_factory=utc_now_naive)
    workspace_id: str = ""
    created_by: str = ""


@dataclass(slots=True)
class CustomTool:
    """A tool added from the UI: an HTTP API call, or an MCP server (all of its tools)."""

    id: str
    name: str  # tool name the model sees (letters, digits, _ -)
    kind: str  # http | mcp
    description: str = ""
    # http: {method, url, params: [{name, description, required}], auth_header}
    # mcp:  {transport: http | stdio, url, command, args: [...], tools: [cached list]}
    config: dict = field(default_factory=dict)
    secret_enc: str = ""  # HTTP auth header value / MCP bearer token (encrypted)
    enabled: bool = True
    scope: str = "personal"  # personal | workspace
    created_at: datetime = field(default_factory=utc_now_naive)
    workspace_id: str = ""
    created_by: str = ""
