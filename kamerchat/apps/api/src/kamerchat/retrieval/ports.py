"""Publieke retrieval-interface. Adapti, `api` en `answer` praten hiertegen."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ChunkMetadata:
    """Broncontext van één chunk, genoeg om een citaat te verantwoorden."""

    vergadering_id: UUID
    vergadering_titel: str
    datum: date
    vergadering_soort: str
    publicatiestatus: str
    bron_url: str
    activiteit_soort: str | None = None
    agendapunt_titel: str | None = None
    agendapunt_onderwerp: str | None = None
    spreker_naam: str | None = None
    spreker_fractie: str | None = None
    spreker_functie: str | None = None
    is_voorzitter: bool = False
    tijd_begin: datetime | None = None


@dataclass(frozen=True, slots=True)
class SourceChunk:
    """Een chunk met zijn tekst en metadata."""

    chunk_id: UUID
    tekst: str
    metadata: ChunkMetadata


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    """Chunk plus score. ``top_cosine`` is het abstention-signaal van de vectorrank."""

    source: SourceChunk
    score: float
    top_cosine: float | None = None


@dataclass(frozen=True, slots=True)
class Filters:
    """Harde filters. Wat hier niet in staat, komt niet in de bronnen."""

    van: date | None = None
    tot: date | None = None
    fractie: str | None = None
    spreker: str | None = None
    vergadering_soort: str | None = None


class Retriever(Protocol):
    """Hybride zoeker."""

    async def search(
        self, query: str, *, k: int = 50, filters: Filters | None = None
    ) -> list[ScoredChunk]:
        """Zoek chunks; hogere score is relevanter."""
        ...

    async def get_source(self, chunk_id: UUID) -> SourceChunk | None:
        """Haal één chunk op, of ``None``."""
        ...


__all__ = ["ChunkMetadata", "Filters", "Retriever", "ScoredChunk", "SourceChunk"]
