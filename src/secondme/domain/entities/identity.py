"""Identity: users, workspaces, memberships, access tokens and model providers.

A workspace is the unit of sharing. Every user gets a personal workspace; team
workspaces have members with roles (owner / editor / viewer). All knowledge,
memory, skills, agents, teams, activity and model providers belong to exactly one
workspace.
"""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

KIND_PERSONAL = "personal"
KIND_TEAM = "team"


@dataclass(slots=True)
class User:
    id: str
    email: str
    name: str
    password_hash: str
    is_admin: bool = False
    is_active: bool = True
    created_at: datetime = field(default_factory=utc_now_naive)
    last_login_at: datetime | None = None


@dataclass(slots=True)
class Workspace:
    id: str
    name: str
    kind: str = KIND_TEAM
    owner_id: str = ""
    # default_provider_id, enrich_provider_id, ai_max_iterations
    settings: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=utc_now_naive)


@dataclass(slots=True)
class Membership:
    id: str
    workspace_id: str
    user_id: str
    role: str
    created_at: datetime = field(default_factory=utc_now_naive)


@dataclass(slots=True)
class ApiToken:
    """Personal access token for Claude Code / VS Code / the runner. Only a hash is stored."""

    id: str
    user_id: str
    name: str
    token_hash: str
    prefix: str  # first characters, for display ("smt_Ab12…")
    created_at: datetime = field(default_factory=utc_now_naive)
    last_used_at: datetime | None = None
    revoked: bool = False


@dataclass(slots=True)
class Provider:
    """A model provider of one workspace. The API key is stored encrypted."""

    id: str
    name: str
    type: str  # anthropic | openai (OpenAI-compatible)
    model: str
    base_url: str = ""
    api_key_enc: str = ""
    tls_mode: str = "system"  # system | custom | insecure
    ca_pem: str = ""
    workspace_id: str = ""
    created_by: str = ""
    created_at: datetime = field(default_factory=utc_now_naive)
