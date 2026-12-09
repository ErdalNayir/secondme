"""Request DTOs for the activity feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel


class ActivityDTO(BaseModel):
    kind: str
    subject: str = ""
    detail: dict = {}
