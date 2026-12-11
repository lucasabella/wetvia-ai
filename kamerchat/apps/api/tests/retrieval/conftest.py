"""Fixtures voor de retrieval-tests: een echte database, of netjes overslaan.

De DB-tests draaien tegen ``TEST_DATABASE_URL``, dan ``DATABASE_URL`` en anders
tegen de URL uit ``.env`` (dezelfde die de app gebruikt). Is er geen database
bereikbaar, dan slaat pytest de tests over in plaats van te falen.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Final
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from kamerchat.db.schema.tables import Chunk, Vergadering
from kamerchat.db.session import session_factory
from kamerchat.embeddings.ports import EmbedKind
from kamerchat.retrieval.adapters.pg import PgRetriever
from kamerchat.retrieval.ports import ChunkMetadata, SourceChunk

VECTOR_DIMENSION: Final = 1024


def _basisvector(index: int) -> list[float]:
    """Eenheidsvector met een 1.0 op ``index``; orthogonaal op de andere."""
    vector = [0.0] * VECTOR_DIMENSION
    vector[index] = 1.0
    return vector


def _neutrale_vector() -> list[float]:
    """Vector die op elke eenheidsvector even ver staat (cosinusafstand ~0,969)."""
    waarde = 1.0 / (VECTOR_DIMENSION**0.5)
    return [waarde] * VECTOR_DIMENSION


class FakeEmbedder:
    """Embedder met vaste vectoren; doet geen netwerk- of modelaanroepen."""

    def __init__(self, vectoren: Mapping[str, Sequence[float]] | None = None) -> None:
        self._vectoren = {tekst: list(vector) for tekst, vector in (vectoren or {}).items()}
        self._standaard = _neutrale_vector()

    @property
    def model(self) -> str:
        """Naam van het nepmodel."""
        return "fake-embedder"

    @property
    def dimension(self) -> int:
        """Breedte van elke vector, gelijk aan de kolom."""
        return VECTOR_DIMENSION

    async def embed(self, texts: Sequence[str], *, kind: EmbedKind) -> list[list[float]]:
        """Geef per tekst de vaste vector, of de neutrale vector."""
        assert kind in ("query", "passage"), kind
        return [list(self._vectoren.get(tekst, self._standaard)) for tekst in texts]


def _resolve_url() -> str | None:
    """Bepaal de database-URL zonder iets te raden: env eerst, dan ``.env``."""
    expliciet = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if expliciet:
        return expliciet
    try:
        from kamerchat.config import Settings

        return Settings().database_url
    except Exception:  # pragma: no cover - alleen als er geen .env is
        return None


@pytest.fixture(scope="session")
def pg_url() -> str:
    """URL van de testdatabase; sla de DB-tests over als er geen is."""
    url = _resolve_url()
    if not url:
        pytest.skip("geen TEST_DATABASE_URL/DATABASE_URL; DB-tests overgeslagen")
    return url


@pytest.fixture
async def pg_engine(pg_url: str) -> AsyncIterator[AsyncEngine]:
    """Engine op de testdatabase; ``pytest.skip`` als de tabellen ontbreken.

    ``NullPool`` omdat elke test zijn eigen event loop heeft: een gepoolde
    psycopg-verbinding is aan één loop gebonden.
    """
    engine = create_async_engine(pg_url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("select 1"))
            await conn.execute(text("select count(*) from chunk"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"database niet bereikbaar of niet gemigreerd: {type(exc).__name__}")
    yield engine
    await engine.dispose()


@pytest.fixture
def pg_session_factory(pg_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Sessiefabriek op de testdatabase."""
    return session_factory(pg_engine)


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    """Embedder zonder netwerk, met een vaste vector voor de vectorproef."""
    return FakeEmbedder({"zonneenergie": _basisvector(2)})


@pytest.fixture
def pg_retriever(
    pg_session_factory: async_sessionmaker[AsyncSession], fake_embedder: FakeEmbedder
) -> PgRetriever:
    """De Postgres-adapter met de nep-embedder."""
    return PgRetriever(pg_session_factory, fake_embedder)


def _chunk(
    vergadering_id: UUID,
    index: int,
    tekst: str,
    spreker: str,
    fractie: str,
    datum: date,
    uur: int,
) -> tuple[Chunk, SourceChunk]:
    """Bouw een ORM-rij plus de bijbehorende poortwaarde."""
    chunk_id = uuid4()
    tijd_begin = datetime(datum.year, datum.month, datum.day, uur, tzinfo=UTC)
    rij = Chunk(
        id=chunk_id,
        vergadering_id=vergadering_id,
        chunk_index=index,
        soort="spreker",
        tekst=tekst,
        spreker_naam=spreker,
        spreker_fractie=fractie,
        spreker_zoek=f"{spreker} {fractie}".lower(),
        tijd_begin=tijd_begin,
        embedding=_basisvector(index),
    )
    bron = SourceChunk(
        chunk_id=chunk_id,
        tekst=tekst,
        metadata=ChunkMetadata(
            vergadering_id=vergadering_id,
            vergadering_titel="Testvergadering over asiel en klimaat",
            datum=datum,
            vergadering_soort="Plenair",
            publicatiestatus="Gecorrigeerd",
            bron_url="https://example.invalid/verslag",
            activiteit_soort="Plenair debat",
            agendapunt_titel="Testagendapunt",
            spreker_naam=spreker,
            spreker_fractie=fractie,
            tijd_begin=tijd_begin,
        ),
    )
    return rij, bron


@pytest.fixture
async def seed(
    pg_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[Mapping[str, SourceChunk]]:
    """Zet één vergadering met drie chunks neer en ruim die daarna op.

    De chunks dekken de drie paden: één met een uniek FTS-woord (``fts``), één
    met een eigen vector (``vector``, hoort bij ``zonneenergie``) en één als
    extra spreker/fractie (``overig``).
    """
    vergadering_id = uuid4()
    rijen = [
        _chunk(
            vergadering_id,
            0,
            "De spreidingswet moet worden ingetrokken, vindt deze fractie.",
            "Geert Wilders",
            "PVV",
            date(2024, 1, 15),
            10,
        ),
        _chunk(
            vergadering_id,
            1,
            "Woningbouw en asielopvang vragen om een langetermijnvisie.",
            "Frans Timmermans",
            "GroenLinks-PvdA",
            date(2024, 3, 20),
            14,
        ),
        _chunk(
            vergadering_id,
            2,
            "Het klimaatbeleid en de stikstofaanpak verdienen haast.",
            "Jan de Vries",
            "VVD",
            date(2025, 2, 1),
            9,
        ),
    ]

    async with pg_session_factory() as session, session.begin():
        session.add(
            Vergadering(
                id=uuid4(),
                vergadering_id=vergadering_id,
                titel="Testvergadering over asiel en klimaat",
                soort="Plenair",
                datum=date(2024, 1, 15),
                publicatiestatus="Gecorrigeerd",
                bron_url="https://example.invalid/verslag",
                api_gewijzigd_op=datetime(2024, 1, 16, tzinfo=UTC),
            )
        )
        await session.flush()
        session.add_all([rij for rij, _ in rijen])

    seed: dict[str, SourceChunk] = {
        "fts": rijen[0][1],
        "overig": rijen[1][1],
        "vector": rijen[2][1],
    }
    try:
        yield seed
    finally:
        async with pg_session_factory() as session, session.begin():
            await session.execute(
                text("delete from vergadering where vergadering_id = :id"),
                {"id": vergadering_id},
            )


__all__ = ["FakeEmbedder", "pg_engine", "pg_retriever", "pg_session_factory", "seed"]
