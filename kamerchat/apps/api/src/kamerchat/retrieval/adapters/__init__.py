"""Adapters van de retrieval-laag.

De kerninterface staat in :mod:`kamerchat.retrieval.ports`. De onderdelen hier
horen bij de *extra* retrieval-operaties die alleen de API gebruikt: sprekers
opzoeken voor de naamautocomplete en tellingen voor ``GET /api/stats``. Ze staan
hier en niet in ``ports`` omdat de answer-pipeline ze niet nodig heeft.

Zowel de Postgres-adapter als de in-memory retriever gebruiken deze waardes, dus
ze staan in dit pakket en niet in één van beide adapters.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class SprekerSuggestie:
    """Eén regel uit de naamautocomplete."""

    naam: str
    fractie: str | None
    aantal: int


@dataclass(frozen=True, slots=True)
class RetrievalStatistieken:
    """Tellingen over het corpus, voor ``GET /api/stats``."""

    vergaderingen: int
    chunks: int
    sprekers: int
    van: date | None
    tot: date | None
    geembed: int
    laatste_verwerkt_op: datetime | None = None


@runtime_checkable
class SprekerZoeker(Protocol):
    """Retriever die ook sprekers kan opzoeken."""

    async def sprekers_suggestie(self, prefix: str, limit: int = 10) -> list[SprekerSuggestie]:
        """Zoek sprekers op (een deel van) hun naam, meest voorkomende eerst."""
        ...


@runtime_checkable
class StatistiekBron(Protocol):
    """Retriever die ook het corpus kan tellen."""

    async def statistieken(self) -> RetrievalStatistieken:
        """Tel vergaderingen, chunks, sprekers en de periode."""
        ...


__all__ = [
    "RetrievalStatistieken",
    "SprekerSuggestie",
    "SprekerZoeker",
    "StatistiekBron",
]
