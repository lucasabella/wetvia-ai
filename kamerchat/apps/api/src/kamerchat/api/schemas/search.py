"""Contracten van de zoek-API: ``/api/search``, ``/api/sources``, ``/api/sprekers``, ``/api/stats``.

De schema's zijn de enige vorm waarin bronnen de API verlaten; de routes bouwen
ze uit de retrieval-poort, zodat er geen losse dicts over de grens gaan.
"""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from kamerchat.retrieval.adapters import RetrievalStatistieken, SprekerSuggestie
from kamerchat.retrieval.ports import ChunkMetadata, ScoredChunk, SourceChunk


class ChunkMetadataSchema(BaseModel):
    """Broncontext van één chunk."""

    model_config = ConfigDict(extra="forbid")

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

    @classmethod
    def from_metadata(cls, metadata: ChunkMetadata) -> ChunkMetadataSchema:
        """Zet de retrieval-metadata om naar het API-schema."""
        return cls(
            vergadering_id=metadata.vergadering_id,
            vergadering_titel=metadata.vergadering_titel,
            datum=metadata.datum,
            vergadering_soort=metadata.vergadering_soort,
            publicatiestatus=metadata.publicatiestatus,
            bron_url=metadata.bron_url,
            activiteit_soort=metadata.activiteit_soort,
            agendapunt_titel=metadata.agendapunt_titel,
            agendapunt_onderwerp=metadata.agendapunt_onderwerp,
            spreker_naam=metadata.spreker_naam,
            spreker_fractie=metadata.spreker_fractie,
            spreker_functie=metadata.spreker_functie,
            is_voorzitter=metadata.is_voorzitter,
            tijd_begin=metadata.tijd_begin,
        )


class SearchResult(BaseModel):
    """Eén treffer in het bronnenpaneel."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: UUID
    tekst: str
    score: float
    metadata: ChunkMetadataSchema

    @classmethod
    def from_scored_chunk(cls, scored: ScoredChunk) -> SearchResult:
        """Zet een gescoorde chunk om naar een API-treffer."""
        return cls(
            chunk_id=scored.source.chunk_id,
            tekst=scored.source.tekst,
            score=scored.score,
            metadata=ChunkMetadataSchema.from_metadata(scored.source.metadata),
        )


class SearchResponse(BaseModel):
    """Antwoord van ``GET /api/search``."""

    model_config = ConfigDict(extra="forbid")

    results: list[SearchResult]


class SourceResponse(BaseModel):
    """Antwoord van ``GET /api/sources/{chunk_id}``."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: UUID
    tekst: str
    metadata: ChunkMetadataSchema

    @classmethod
    def from_source_chunk(cls, source: SourceChunk) -> SourceResponse:
        """Zet een chunk om naar het API-schema."""
        return cls(
            chunk_id=source.chunk_id,
            tekst=source.tekst,
            metadata=ChunkMetadataSchema.from_metadata(source.metadata),
        )


class SprekerItem(BaseModel):
    """Eén regel in de sprekerautocomplete."""

    model_config = ConfigDict(extra="forbid")

    naam: str
    fractie: str | None = None
    aantal: int

    @classmethod
    def from_suggestie(cls, suggestie: SprekerSuggestie) -> SprekerItem:
        """Zet een suggestie om naar het API-schema."""
        return cls(naam=suggestie.naam, fractie=suggestie.fractie, aantal=suggestie.aantal)


class SprekersResponse(BaseModel):
    """Antwoord van ``GET /api/sprekers``."""

    model_config = ConfigDict(extra="forbid")

    sprekers: list[SprekerItem]


class StatsResponse(BaseModel):
    """Antwoord van ``GET /api/stats``."""

    model_config = ConfigDict(extra="forbid")

    vergaderingen: int
    chunks: int
    sprekers: int
    van: date | None = None
    tot: date | None = None
    geembed: int

    @classmethod
    def from_statistieken(cls, statistieken: RetrievalStatistieken) -> StatsResponse:
        """Zet de tellingen om naar het API-schema."""
        return cls(
            vergaderingen=statistieken.vergaderingen,
            chunks=statistieken.chunks,
            sprekers=statistieken.sprekers,
            van=statistieken.van,
            tot=statistieken.tot,
            geembed=statistieken.geembed,
        )


__all__ = [
    "ChunkMetadataSchema",
    "SearchResponse",
    "SearchResult",
    "SourceResponse",
    "SprekerItem",
    "SprekersResponse",
    "StatsResponse",
]
