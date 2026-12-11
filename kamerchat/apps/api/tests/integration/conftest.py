"""Fixtures voor de end-to-end test: echte XML, echte database, fake LLM."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from kamerchat.db.engine import create_engine, dispose
from kamerchat.db.session import session_factory
from kamerchat.ingest.service import VerslagIngestor
from kamerchat.tk.models import VerslagMeta

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "verslag_commissie_2024-01-30.xml"


def _db_url() -> str | None:
    """Eerst expliciet, dan uit de omgeving, dan uit ``.env`` via Settings."""
    expliciet = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if expliciet:
        return expliciet
    try:
        from kamerchat.config import Settings

        return Settings().database_url
    except Exception:  # noqa: BLE001 - geen .env betekent gewoon overslaan
        return None


class StubClient:
    """Levert de fixture in plaats van een HTTP-request."""

    def __init__(self, xml: bytes) -> None:
        self._xml = xml

    async def download_verslag(self, _verslag_id: UUID) -> bytes:
        return self._xml


@dataclass(frozen=True, slots=True)
class Seeded:
    """Wat de test nodig heeft nadat het verslag is ingelezen."""

    vergadering_id: UUID
    verslag_id: UUID


@pytest.fixture(scope="session")
def database_url() -> str:
    url = _db_url()
    if not url:
        pytest.skip("geen TEST_DATABASE_URL/DATABASE_URL; DB-tests overgeslagen")
    return url


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_engine(database_url)
    try:
        yield eng
    finally:
        await dispose(eng)


@pytest.fixture
async def fabriek(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return session_factory(engine)


@pytest.fixture
async def seeded(
    fabriek: async_sessionmaker[AsyncSession], engine: AsyncEngine
) -> AsyncIterator[Seeded]:
    """Lees de echte fixture in en ruim hem daarna op."""
    from kamerchat.embeddings.adapters.fake import FakeEmbedder

    xml = FIXTURE.read_bytes()
    verslag_id, vergadering_id = uuid4(), uuid4()
    meta = VerslagMeta(
        id=verslag_id,
        vergadering_id=vergadering_id,
        publicatiestatus="Gecorrigeerd",
        publicatie_soort="Eindpublicatie",
        content_type="text/xml",
        content_length=len(xml),
        api_gewijzigd_op=datetime(2026, 1, 1, tzinfo=UTC),
        datum=date(2024, 1, 30),
        vergadering_soort="Commissie",
        titel="testvergadering",
        vergaderjaar="2023-2024",
    )
    ingestor = VerslagIngestor(
        fabriek,
        cast(Any, StubClient(xml)),
        base_url="https://example.test",
        embedder=FakeEmbedder(dimension=1024),
    )
    chunks, _ = await ingestor.ingest(meta)
    assert chunks > 0
    try:
        yield Seeded(vergadering_id=vergadering_id, verslag_id=verslag_id)
    finally:
        async with engine.begin() as conn:
            await conn.execute(
                text("delete from vergadering where vergadering_id = :id"),
                {"id": vergadering_id},
            )
            await conn.execute(
                text(
                    """
                    delete from spreker s
                     where not exists (select 1 from chunk c where c.spreker_id = s.id)
                    """
                )
            )
