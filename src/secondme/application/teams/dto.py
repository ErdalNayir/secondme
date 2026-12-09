"""Request DTOs for the teams feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class TeamDTO(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    goal: str = ""
    mode: str = "hierarchical"
    member_ids: list[str] = []
    supervisor_id: str = ""
    rounds: int = 2


class TeamUpdateDTO(BaseModel):
    name: str | None = None
    goal: str | None = None
    mode: str | None = None
    member_ids: list[str] | None = None
    supervisor_id: str | None = None
    rounds: int | None = Field(default=None, ge=1, le=5)


class RunTeamDTO(BaseModel):
    task: str = Field(min_length=1)
    workdir: str = ""
