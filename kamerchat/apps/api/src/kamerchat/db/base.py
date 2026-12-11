"""Declaratieve basis voor alle tabellen."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Gemeenschappelijke metadata."""


__all__ = ["Base"]
