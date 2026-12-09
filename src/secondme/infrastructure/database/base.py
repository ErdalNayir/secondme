"""SQLAlchemy declarative base (2.0 style)."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class shared by every ORM model in this service."""
