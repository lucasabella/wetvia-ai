"""Contract van ``GET /api/health``."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthComponent(BaseModel):
    """Status van één onderdeel."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    detail: str


class HealthResponse(BaseModel):
    """Volledige gezondheid van de dienst."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded"]
    version: str
    database: HealthComponent
    embeddings: HealthComponent
    llm: HealthComponent


__all__ = ["HealthComponent", "HealthResponse"]
