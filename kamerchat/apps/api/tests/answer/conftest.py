"""Fixtures voor de answer-tests: chunks zonder database, zonder netwerk."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from uuid import UUID, uuid4

import pytest

from kamerchat.retrieval.ports import ChunkMetadata, ScoredChunk, SourceChunk


@pytest.fixture
def maak_chunk() -> Callable[..., ScoredChunk]:
    """Fabriek voor een :class:`ScoredChunk` met Kamer-metadata."""

    def _maak(
        tekst: str,
        *,
        spreker: str | None = "Frans Timmermans",
        fractie: str | None = "GroenLinks-PvdA",
        datum: date = date(2024, 6, 12),
        titel: str = "86e vergadering, woensdag 12 juni 2024",
        agendapunt: str | None = "Spreidingswet",
        top_cosine: float | None = 0.81,
        score: float = 1.0,
        publicatiestatus: str = "Gecorrigeerd",
        tijd: datetime | None = None,
        chunk_id: UUID | None = None,
    ) -> ScoredChunk:
        metadata = ChunkMetadata(
            vergadering_id=uuid4(),
            vergadering_titel=titel,
            datum=datum,
            vergadering_soort="Plenair",
            publicatiestatus=publicatiestatus,
            bron_url="https://example.invalid/verslag",
            activiteit_soort="Plenair debat",
            agendapunt_titel=agendapunt,
            agendapunt_onderwerp=agendapunt,
            spreker_naam=spreker,
            spreker_fractie=fractie,
            spreker_functie="lid",
            tijd_begin=tijd or datetime(datum.year, datum.month, datum.day, 14, 30),
        )
        source = SourceChunk(chunk_id=chunk_id or uuid4(), tekst=tekst, metadata=metadata)
        return ScoredChunk(source=source, score=score, top_cosine=top_cosine)

    return _maak


@pytest.fixture
def brontekst() -> str:
    """Een spreekbeurt waar letterlijke citaten uit te halen zijn."""
    return (
        "Voorzitter, de spreidingswet is een slecht wetsvoorstel. Gemeenten moeten zelf "
        "kunnen beslissen over de opvang van asielzoekers, en dat staat er nu niet in."
    )
