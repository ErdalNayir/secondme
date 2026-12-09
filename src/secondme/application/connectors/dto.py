"""Request DTOs for the connectors feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class ConnectionDTO(BaseModel):
    kind: str = Field(pattern="^(github|azure_devops)$")
    name: str = Field(default="", max_length=120)
    scope: str = Field(default="personal", pattern="^(personal|workspace)$")
    config: dict = {}
    token: str = Field(min_length=1, max_length=4000)


class ConnectionUpdateDTO(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    token: str | None = Field(default=None, max_length=4000)
    config: dict | None = None


class GoogleStartDTO(BaseModel):
    name: str = Field(default="Google", max_length=120)
    scope: str = Field(default="personal", pattern="^(personal|workspace)$")
    # empty = use SecondMe's Google client (set up once by an admin)
    client_id: str = Field(default="", max_length=500)
    client_secret: str = Field(default="", max_length=500)


class GoogleAppDTO(BaseModel):
    client_id: str = Field(default="", max_length=500)
    client_secret: str = Field(default="", max_length=500)
    clear: bool = False


class IssueDTO(BaseModel):
    repo: str
    title: str = Field(min_length=1, max_length=256)
    body: str = ""
    connection: str = ""


class GitHubPullDTO(BaseModel):
    repo: str
    title: str = Field(min_length=1, max_length=256)
    head: str
    base: str = "main"
    body: str = ""
    connection: str = ""


class WorkItemDTO(BaseModel):
    project: str = ""
    title: str = Field(min_length=1, max_length=256)
    item_type: str = "Task"
    description: str = ""
    connection: str = ""


class WorkItemUpdateDTO(BaseModel):
    state: str = ""
    comment: str = ""
    connection: str = ""


class DevOpsPullDTO(BaseModel):
    project: str = ""
    repo: str
    source: str
    target: str = "main"
    title: str = Field(min_length=1, max_length=256)
    description: str = ""
    connection: str = ""


class GitDTO(BaseModel):
    folder: str = Field(min_length=1, max_length=1000)
    url: str = ""
    branch: str = ""
    message: str = ""
    name: str = ""
    runner_id: str = ""
    allow_protected: bool = False


class GitAuthDTO(BaseModel):
    url: str


class MicrosoftStartDTO(BaseModel):
    name: str = Field(default="Microsoft 365", max_length=120)
    scope: str = Field(default="personal", pattern="^(personal|workspace)$")


class MicrosoftAppDTO(BaseModel):
    client_id: str = Field(default="", max_length=200)
    client_secret: str = Field(default="", max_length=500)  # optional (desktop / public client needs none)
    tenant: str = Field(default="", max_length=200)  # "" = common
    clear: bool = False
