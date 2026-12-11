"""Sessiefabriek voor request-scoped werk."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker


def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Maak een sessiefabriek; ``expire_on_commit=False`` zodat objecten leesbaar blijven."""
    return async_sessionmaker(engine, expire_on_commit=False)


__all__ = ["session_factory"]
