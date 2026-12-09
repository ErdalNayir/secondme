"""Connection — a link to an outside service (GitHub, Azure DevOps, Google) with its credential.

  scope "personal"   only its creator can see or use it (your own PAT / Google account)
  scope "workspace"  shared with the workspace; only owners create/change it, editors use it

The secret (PAT or OAuth refresh token) is stored AES-GCM encrypted, bound to the
connection id, and is never returned by the API.
"""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

KINDS = ("github", "azure_devops", "google", "microsoft")
SCOPE_PERSONAL, SCOPE_WORKSPACE = "personal", "workspace"


@dataclass(slots=True)
class Connection:
    id: str
    kind: str
    name: str
    scope: str = SCOPE_PERSONAL
    # github: {base_url}, azure_devops: {org_url, default_project}, google: {client_id, scopes, email}
    config: dict = field(default_factory=dict)
    secret_enc: str = ""
    status: str = "active"  # active | pending (OAuth not finished) | error
    status_detail: str = ""
    account: str = ""  # who the credential belongs to (login / email), filled by the connection test
    oauth_state_hash: str = ""  # pending OAuth only (single use)
    created_at: datetime = field(default_factory=utc_now_naive)
    last_checked_at: datetime | None = None
    workspace_id: str = ""
    created_by: str = ""
