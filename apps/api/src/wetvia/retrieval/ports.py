"""Public retrieval types and port."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol
from uuid import UUID

LegalStatus = Literal["geldend", "toekomstig", "vervallen"]
ArticleStatus = Literal["geldend", "vervallen"]
SearchMode = Literal["fts", "vector", "hybrid"]


@dataclass(frozen=True, slots=True)
class SourceMetadata:
    """Legal provenance and validity attached to one parsed chunk."""

    bwb_id: str
    regeling_titel: str
    artikel: str
    lid: str | None
    onderdeel: str | None
    opschrift: str | None
    kop_pad: str
    bron_url: str
    toestand_url: str
    geldig_vanaf: date
    geldig_tot: date | None
    status: LegalStatus
    artikel_status: ArticleStatus


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """Chunk text and its source metadata, usable by search and citation UI."""

    chunk_id: UUID
    tekst: str
    metadata: SourceMetadata


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    """One source document with its mode-specific retrieval score."""

    source: SourceDocument
    score: float


@dataclass(frozen=True, slots=True)
class RegulationCoverage:
    """Local coverage, with source modification date distinct from sync time."""

    bwb_id: str
    titel: str
    geldig_vanaf: date | None
    geldig_tot: date | None
    bron_gewijzigd: date | None
    versies: int
    fragmenten: int
    met_embedding: int


class Retriever(Protocol):
    """Async read port for date-aware legal retrieval and source lookup."""

    async def search(
        self,
        query: str,
        peildatum: date,
        k: int = 8,
        *,
        include_future: bool = False,
        mode: SearchMode = "hybrid",
    ) -> list[ScoredChunk]:
        """Return up to ``k`` relevant, date-valid source chunks."""

    async def coverage(self, peildatum: date) -> list[RegulationCoverage]:
        """Include tracked regulations even when no active text is indexed."""

    async def snapshot(self, peildatum: date) -> list[SourceDocument]:
        """Read all active text for a private offline export without vectors."""

    async def articles(
        self, bwb_id: str, numbers: tuple[str, ...], peildatum: date
    ) -> list[SourceDocument]:
        """Read every active chunk for the requested provisions without ranking."""

    async def get_source(
        self,
        chunk_id: UUID,
        *,
        peildatum: date | None = None,
    ) -> SourceDocument | None:
        """Return source content and provenance for a chunk UUID, if it exists."""


__all__ = [
    "ArticleStatus",
    "LegalStatus",
    "RegulationCoverage",
    "Retriever",
    "ScoredChunk",
    "SearchMode",
    "SourceDocument",
    "SourceMetadata",
]
