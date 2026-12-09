"""Request DTOs for the integrations feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel


class ToggleDTO(BaseModel):
    enabled: bool = True
