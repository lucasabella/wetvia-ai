"""In-memory retriever: dezelfde interface, geen database.

Bedoeld voor tests en voor de app zonder Postgres. De score is een simpele
token-overlap met een bonus als de hele zoekterm letterlijk in de chunk staat;
er is geen vectorrekening en dus ook geen ``top_cosine``.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from uuid import UUID

from kamerchat.retrieval.adapters import RetrievalStatistieken, SprekerSuggestie
from kamerchat.retrieval.ports import ChunkMetadata, Filters, ScoredChunk, SourceChunk

_TOKEN = re.compile(r"[^\w]+", re.UNICODE)
#: Minimale tokenlengte; losse letters leveren alleen ruis op.
_MIN_TOKEN_LENGTE = 2
#: Bonus als de volledige zoekvraag letterlijk in de chunk staat.
_HELE_VRAAG_BONUS = 0.5


def _tokens(tekst: str) -> list[str]:
    """Splits tekst in unieke tokens van minstens twee tekens, in kleine letters."""
    gezien: dict[str, None] = {}
    for token in _TOKEN.split(tekst.lower()):
        if len(token) >= _MIN_TOKEN_LENGTE:
            gezien.setdefault(token, None)
    return list(gezien)


def _hooi(metadata: ChunkMetadata) -> str:
    """Alle doorzoekbare velden van een chunk als één string."""
    delen = [
        metadata.spreker_naam,
        metadata.spreker_fractie,
        metadata.agendapunt_titel,
        metadata.agendapunt_onderwerp,
        metadata.activiteit_soort,
        metadata.vergadering_titel,
    ]
    return " ".join(deel for deel in delen if deel).lower()


def _past_binnen(metadata: ChunkMetadata, filters: Filters | None) -> bool:
    """Pas dezelfde harde filters toe als de Postgres-adapter."""
    if filters is None:
        return True
    if filters.van is not None and metadata.datum < filters.van:
        return False
    if filters.tot is not None and metadata.datum > filters.tot:
        return False
    if (
        filters.fractie is not None
        and filters.fractie.strip()
        and (metadata.spreker_fractie or "") != filters.fractie.strip()
    ):
        return False
    if (
        filters.spreker is not None
        and filters.spreker.strip()
        and filters.spreker.strip().lower() not in (metadata.spreker_naam or "").lower()
    ):
        return False
    soort = filters.vergadering_soort.strip() if filters.vergadering_soort else ""
    return not soort or (metadata.vergadering_soort or "") == soort


class InMemoryRetriever:
    """Retriever op een vaste lijst chunks; deterministisch en zonder I/O."""

    def __init__(self, chunks: Sequence[SourceChunk]) -> None:
        """Bewaar de chunks in de volgorde waarin ze zijn meegegeven."""
        self._chunks = tuple(chunks)
        self._per_id = {chunk.chunk_id: chunk for chunk in chunks}

    async def search(
        self, query: str, *, k: int = 50, filters: Filters | None = None
    ) -> list[ScoredChunk]:
        """Zoek op tokenoverlap; hogere score is relevanter."""
        termen = _tokens(query)
        if k < 1 or not termen:
            return []

        vraag = query.strip().lower()
        resultaten: list[ScoredChunk] = []
        for chunk in self._chunks:
            if not _past_binnen(chunk.metadata, filters):
                continue
            hooi = f"{_hooi(chunk.metadata)} {chunk.tekst.lower()}"
            treffers = sum(1 for term in termen if term in hooi)
            if treffers == 0:
                continue
            score = treffers / len(termen)
            if vraag and vraag in hooi:
                score += _HELE_VRAAG_BONUS
            resultaten.append(ScoredChunk(source=chunk, score=score, top_cosine=None))

        resultaten.sort(key=lambda chunk: (-chunk.score, str(chunk.source.chunk_id)))
        return resultaten[:k]

    async def get_source(self, chunk_id: UUID) -> SourceChunk | None:
        """Geef de chunk met dit id, of ``None``."""
        return self._per_id.get(chunk_id)

    async def sprekers_suggestie(self, prefix: str, limit: int = 10) -> list[SprekerSuggestie]:
        """Zoek sprekers wier naam de zoekterm bevat, meest voorkomende eerst."""
        zoek = prefix.strip().lower()
        if not zoek:
            return []

        tellers: dict[tuple[str, str | None], int] = {}
        for chunk in self._chunks:
            naam = chunk.metadata.spreker_naam
            if naam is None or zoek not in naam.lower():
                continue
            sleutel = (naam, chunk.metadata.spreker_fractie)
            tellers[sleutel] = tellers.get(sleutel, 0) + 1

        suggesties = [
            SprekerSuggestie(naam=naam, fractie=fractie, aantal=aantal)
            for (naam, fractie), aantal in tellers.items()
        ]
        suggesties.sort(key=lambda s: (-s.aantal, s.naam, s.fractie or ""))
        return suggesties[: max(limit, 1)]

    async def statistieken(self) -> RetrievalStatistieken:
        """Tel wat er in de lijst zit; er zijn geen embeddings, dus ``geembed`` is 0."""
        vergaderingen = {chunk.metadata.vergadering_id for chunk in self._chunks}
        sprekers = {
            chunk.metadata.spreker_naam
            for chunk in self._chunks
            if chunk.metadata.spreker_naam is not None
        }
        datums = [chunk.metadata.datum for chunk in self._chunks]
        return RetrievalStatistieken(
            vergaderingen=len(vergaderingen),
            chunks=len(self._chunks),
            sprekers=len(sprekers),
            van=min(datums) if datums else None,
            tot=max(datums) if datums else None,
            geembed=0,
            laatste_verwerkt_op=None,
        )


__all__ = ["InMemoryRetriever"]
