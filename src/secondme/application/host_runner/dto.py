"""Request DTOs for the host runner feature (validated by FastAPI, mapped to commands)."""

from pydantic import BaseModel, Field


class ConnectHostRunnerDTO(BaseModel):
    server: str = Field(min_length=8, max_length=500)  # e.g. https://secondme.company.com
    email: str = Field(default="", max_length=320)
    password: str = Field(default="", max_length=500)
    token: str = Field(default="", max_length=500)  # instead of email + password: an access token
