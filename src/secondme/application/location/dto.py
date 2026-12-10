"""Request DTOs for the location feature."""

from pydantic import BaseModel, Field


class ReportLocationDTO(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0)  # metres, as navigator.geolocation gives it
