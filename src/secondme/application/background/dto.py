"""Request DTOs for the background feature."""

from pydantic import BaseModel


class AutostartDTO(BaseModel):
    enabled: bool
