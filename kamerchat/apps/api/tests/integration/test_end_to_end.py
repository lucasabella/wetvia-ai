"""Echte XML -> Postgres -> hybride zoeken -> antwoord met verificatie.

Deze test bewijst de hele keten zonder netwerk en zonder betaald model: de
parser leest een echte verslag-XML, de ingest schrijft echte rijen, de retriever
zoekt hybride in Postgres, en de pipeline verifieert het citaat tegen de chunk.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kamerchat.api.app import create_app
from kamerchat.api.deps import HealthContext
from kamerchat.answer.pipeline import AnswerPipeline
from kamerchat.db.engine import DbStatus
from kamerchat.embeddings.adapters.fake import FakeEmbedder
from kamerchat.llm.adapters.fake import FakeLlm
from kamerchat.retrieval.adapters.pg import PgRetriever


async def _eerste_chunk(fabriek: async_sessionmaker[AsyncSession], seeded: Any) -> Any:
    async with fabriek() as session:
        rij = (
            await session.execute(
                text(
                    """
                    select id, tekst, spreker_naam
                      from chunk
                     where vergadering_id = :id
                       and soort = 'spreker'
                     order by chunk_index
                     limit 1
                    """
                ),
                {"id": seeded.vergadering_id},
            )
        ).one()
    return rij


def _app(retriever: PgRetriever, llm: FakeLlm, fabriek: async_sessionmaker[AsyncSession]) -> Any:
    async def check_db() -> DbStatus:
        return DbStatus(ok=True, detail="ok", embedding_dimension=1024, active_model="fake")

    pipeline = AnswerPipeline(retriever, llm, abstention_tau=0.0, max_sources=4)
    return create_app(
        HealthContext(
            version="test",
            embedding_model="fake",
            embedding_dimension=1024,
            llm_model="fake",
            check_db=check_db,
        ),
        retriever=retriever,
        answer_pipeline=pipeline,
        session_factory=fabriek,
        llm_model="fake",
    )


@pytest.fixture
async def client(
    fabriek: async_sessionmaker[AsyncSession], seeded: Any
) -> AsyncIterator[Any]:
    retriever = PgRetriever(fabriek, FakeEmbedder(dimension=1024))
    # Het antwoord moet rusten op een chunk die de retriever echt meeneemt;
    # anders schrapt de pipeline het punt terecht als "niet in de bronnen".
    gevonden = await retriever.search("Wat is er gezegd?", k=4)
    assert gevonden, "de retriever moet chunks vinden in de ingelezen fixture"
    bron = gevonden[0].source
    rij = (bron.chunk_id, bron.tekst)
    quote = " ".join(rij[1].split()[:12])
    antwoord = (
        "{"
        '"status": "beantwoord",'
        '"samenvatting": "De spreker zei dit in de vergadering.",'
        '"punten": [{"tekst": "Er is gesproken over het onderwerp.", '
        f'"bron_ids": ["{rij[0]}"]}}],'
        '"citaten": [{"bron_id": "' + str(rij[0]) + '", "quote": "' + quote.replace('"', "'") + '"}],'
        '"voorbehouden": [],'
        '"vervolgvragen": ["Wat zei de minister?"]'
        "}"
    )
    llm = FakeLlm(antwoorden=antwoord)
    app = _app(retriever, llm, fabriek)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        ac.llm = llm  # type: ignore[attr-defined]
        yield ac


async def test_search_gebruikt_de_echte_index(client: Any, seeded: Any) -> None:
    response = await client.get("/api/search", params={"q": "vergadering", "k": 5})
    assert response.status_code == 200
    resultaten = response.json()["results"]
    assert resultaten, "de hybride zoekactie moet iets vinden in de ingelezen chunks"
    assert all(r["metadata"]["vergadering_id"] == str(seeded.vergadering_id) for r in resultaten)
    assert resultaten[0]["metadata"]["bron_url"].startswith("https://example.test")


async def test_chat_geeft_een_geverifieerd_citaat(client: Any, seeded: Any) -> None:
    response = await client.post(
        "/api/chat", json={"messages": [{"role": "user", "content": "Wat is er gezegd?"}]}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "beantwoord", body
    assert body["punten"], "een beantwoord antwoord moet punten hebben"
    assert body["bronnen"], "de gebruikte bronnen moeten terugkomen"
    assert body["model"] == "fake"
    bron_ids = {b["chunk_id"] for b in body["bronnen"]}
    assert set(body["punten"][0]["bron_ids"]) <= bron_ids
    assert body["citaten"], "het citaat moet de verificatie overleven"
    citaat = body["citaten"][0]
    bron = next(b for b in body["bronnen"] if b["chunk_id"] == citaat["bron_id"])
    assert citaat["quote"] in bron["tekst"]


async def test_health_en_stats_op_de_echte_database(
    client: Any, seeded: Any
) -> None:
    health = (await client.get("/api/health")).json()
    assert health["status"] == "ok"
    stats = (await client.get("/api/stats")).json()
    assert stats["chunks"] >= 1
    assert stats["vergaderingen"] >= 1


async def test_feedback_wordt_opgeslagen(client: Any, seeded: Any) -> None:
    response = await client.post(
        "/api/feedback",
        json={
            "vraag": "Wat is er gezegd?",
            "antwoord": {"status": "beantwoord"},
            "chunk_ids": [],
            "score": 1,
        },
    )
    assert response.status_code == 204
