"""Request DTOs for the audit feature."""

from pydantic import BaseModel


class AuditRetentionDTO(BaseModel):
    days: int
