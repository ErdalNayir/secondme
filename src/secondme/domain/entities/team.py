"""Team — several agents working together in one orchestration mode."""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

# Members run one after another; each gets the previous member's output.
MODE_SEQUENTIAL = "sequential"
# A supervisor delegates sub-tasks to members (members are its tools).
MODE_HIERARCHICAL = "hierarchical"
# Members discuss in rounds on a shared transcript, then the result is synthesized.
MODE_COOPERATIVE = "cooperative"

TEAM_MODES = (MODE_SEQUENTIAL, MODE_HIERARCHICAL, MODE_COOPERATIVE)


@dataclass(slots=True)
class Team:
    id: str
    name: str
    goal: str
    mode: str
    member_ids: list[str] = field(default_factory=list)
    supervisor_id: str = ""  # hierarchical mode only
    rounds: int = 2  # cooperative mode only
    created_at: datetime = field(default_factory=utc_now_naive)
    # Tenancy: set automatically by the repository from the request scope.
    workspace_id: str = ""
    created_by: str = ""
