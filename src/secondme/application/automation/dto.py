"""Request DTOs for automation (watches, custom tools)."""

from pydantic import BaseModel, Field


class WatchDTO(BaseModel):
    kind: str = Field(pattern="^(gmail|outlook|devops_work_items|github_issues|youtube_channel)$")
    label: str = Field(default="", max_length=200)
    query: str = Field(default="", max_length=500)
    connection: str = Field(default="", max_length=120)


class WatchStateDTO(BaseModel):
    active: bool


class CustomToolDTO(BaseModel):
    kind: str = Field(pattern="^(python|http|mcp)$")
    name: str = Field(min_length=2, max_length=41)
    description: str = Field(default="", max_length=2000)
    scope: str = Field(default="personal", pattern="^(personal|workspace)$")
    config: dict = {}
    secret: str = Field(default="", max_length=4000)  # HTTP auth header value / MCP bearer token


class CustomToolUpdateDTO(BaseModel):
    enabled: bool | None = None
    description: str | None = Field(default=None, max_length=2000)
    config: dict | None = None
    secret: str | None = Field(default=None, max_length=4000)
