"""Request DTOs for the identity feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class CredentialsDTO(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=200)
    name: str = ""


class PasswordDTO(BaseModel):
    current: str
    new: str = Field(min_length=8, max_length=200)


class TokenDTO(BaseModel):
    name: str = Field(default="token", max_length=120)


class WorkspaceDTO(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class MemberDTO(BaseModel):
    email: str
    role: str = "editor"


class NewUserDTO(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=200)
    name: str = ""
    is_admin: bool = False


class UserFlagsDTO(BaseModel):
    is_active: bool | None = None
    is_admin: bool | None = None
