"""De zoek-API tegen de app, met de in-memory retriever: geen database nodig."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import date
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from kamerchat.api.app import create_app
from kamerchat.api.deps import HealthContext
from kamerchat.db.engine import DbStatus
from kamerchat.retrieval.adapters import SprekerZoeker, StatistiekBron
from kamerchat.retrieval.ports import (
    ChunkMetadata,
    Filters,
    Retriever,
    ScoredChunk,
    SourceChunk,
)
from kamerchat.retrieval.testing import InMemoryRetriever

VERGADERING_EEN = UUID("aaaaaaaa-0000-0000-0000-000000000001")
VERGADERING_TWEE = UUID("aaaaaaaa-0000-0000-0000-000000000002")
CHUNK_FTS = UUID("bbbbbbbb-0000-0000-0000-000000000001")
CHUNK_ASIEL = UUID("bbbbbbbb-0000-0000-0000-000000000002")
CHUNK_KLIMAAT = UUID("bbbbbbbb-0000-0000-0000-000000000003")


def _metadata(
    *,
    vergadering_id: UUID,
    datum: date,
    spreker: str,
    fractie: str,
) -> ChunkMetadata:
    """Broncontext van een testchunk."""
    return ChunkMetadata(
        vergadering_id=vergadering_id,
        vergadering_titel="Testvergadering",
        datum=datum,
        vergadering_soort="Plenair",
        publicatiestatus="Gecorrigeerd",
        bron_url="https://example.invalid/verslag",
        agendapunt_titel="Testagendapunt",
        spreker_naam=spreker,
        spreker_fractie=fractie,
    )


def _chunks() -> list[SourceChunk]:
    """Drie chunks: één met een uniek FTS-woord, twee voor de filters."""
    return [
        SourceChunk(
            chunk_id=CHUNK_FTS,
            tekst="De spreidingswet moet worden ingetrokken.",
            metadata=_metadata(
                vergadering_id=VERGADERING_EEN,
                datum=date(2024, 1, 15),
                spreker="Geert Wilders",
                fractie="PVV",
            ),
        ),
        SourceChunk(
            chunk_id=CHUNK_ASIEL,
            tekst="Woningbouw en asielopvang vragen om een visie.",
            metadata=_metadata(
                vergadering_id=VERGADERING_EEN,
                datum=date(2024, 3, 20),
                spreker="Frans Timmermans",
                fractie="GroenLinks-PvdA",
            ),
        ),
        SourceChunk(
            chunk_id=CHUNK_KLIMAAT,
            tekst="Het klimaatbeleid verdient haast.",
            metadata=_metadata(
                vergadering_id=VERGADERING_TWEE,
                datum=date(2025, 2, 1),
                spreker="Jan de Vries",
                fractie="VVD",
            ),
        ),
    ]


def _app(retriever: InMemoryRetriever | None) -> FastAPI:
    """Bouw de app zoals de hoofdagent hem straks bouwt: vier routers erbij."""

    async def check_db() -> DbStatus:
        return DbStatus(ok=True, detail="ok", embedding_dimension=1024, active_model="test-model")

    app = create_app(
        HealthContext(
            version="0.0.0-test",
            embedding_model="test-model",
            embedding_dimension=1024,
            llm_model="test-llm",
            check_db=check_db,
        ),
        retriever=retriever,
    )
    return app


@pytest.fixture
async def zoek_client() -> AsyncIterator[AsyncClient]:
    """Client tegen de app met de in-memory retriever."""
    app = _app(InMemoryRetriever(_chunks()))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest.fixture
async def lege_client() -> AsyncIterator[AsyncClient]:
    """Client tegen de app zonder retriever: alles wat retrieval nodig heeft is 503."""
    app = _app(None)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_openapi_beschrijft_de_routes(zoek_client: AsyncClient) -> None:
    """De vier routes staan met hun parameters in het schema."""
    schema = (await zoek_client.get("/api/openapi.json")).json()

    zoek_params = [param["name"] for param in schema["paths"]["/api/search"]["get"]["parameters"]]
    assert zoek_params == ["q", "van", "tot", "fractie", "spreker", "k"]
    assert "/api/sources/{chunk_id}" in schema["paths"]
    assert "/api/sprekers" in schema["paths"]
    assert "/api/stats" in schema["paths"]


async def test_search_geeft_treffers(zoek_client: AsyncClient) -> None:
    """Een bekend woord komt terug met score en volledige metadata."""
    response = await zoek_client.get("/api/search", params={"q": "spreidingswet"})

    assert response.status_code == 200
    results = response.json()["results"]
    assert [result["chunk_id"] for result in results] == [str(CHUNK_FTS)]
    eerste = results[0]
    assert eerste["tekst"] == "De spreidingswet moet worden ingetrokken."
    assert eerste["score"] > 0
    assert eerste["metadata"]["spreker_naam"] == "Geert Wilders"
    assert eerste["metadata"]["spreker_fractie"] == "PVV"
    assert eerste["metadata"]["datum"] == "2024-01-15"
    assert eerste["metadata"]["vergadering_id"] == str(VERGADERING_EEN)


async def test_search_zonder_treffer_is_leeg(zoek_client: AsyncClient) -> None:
    """Een vraag die nergens in voorkomt levert een lege lijst, geen fout."""
    response = await zoek_client.get("/api/search", params={"q": "raketwetenschap"})

    assert response.status_code == 200
    assert response.json() == {"results": []}


@pytest.mark.parametrize("params", [{"q": ""}, {"q": "   "}, {}])
async def test_search_zonder_q_is_422(zoek_client: AsyncClient, params: dict[str, str]) -> None:
    """Een lege of ontbrekende q is een 422 met een leesbare detail."""
    response = await zoek_client.get("/api/search", params=params)

    assert response.status_code == 422


async def test_search_k_te_groot_is_422(zoek_client: AsyncClient) -> None:
    """k buiten 1..50 is ongeldige invoer."""
    response = await zoek_client.get("/api/search", params={"q": "spreidingswet", "k": 0})

    assert response.status_code == 422


async def test_search_fractiefilter(zoek_client: AsyncClient) -> None:
    """De fractie is een hard filter, ook als de tekst wel matcht."""
    binnen = await zoek_client.get("/api/search", params={"q": "spreidingswet", "fractie": "PVV"})
    assert [result["chunk_id"] for result in binnen.json()["results"]] == [str(CHUNK_FTS)]

    buiten = await zoek_client.get("/api/search", params={"q": "spreidingswet", "fractie": "VVD"})
    assert buiten.json()["results"] == []


async def test_search_sprekerfilter(zoek_client: AsyncClient) -> None:
    """Het sprekerfilter werkt op een deel van de naam."""
    response = await zoek_client.get(
        "/api/search", params={"q": "spreidingswet", "spreker": "wilders"}
    )

    assert [result["chunk_id"] for result in response.json()["results"]] == [str(CHUNK_FTS)]


async def test_search_datumfilter(zoek_client: AsyncClient) -> None:
    """``van`` en ``tot`` begrenzen de periode; buiten bereik blijft leeg."""
    binnen = await zoek_client.get(
        "/api/search", params={"q": "asielopvang", "van": "2024-03-01", "tot": "2024-03-31"}
    )
    assert [result["chunk_id"] for result in binnen.json()["results"]] == [str(CHUNK_ASIEL)]

    buiten = await zoek_client.get("/api/search", params={"q": "asielopvang", "tot": "2024-01-31"})
    assert buiten.json()["results"] == []


async def test_search_k_beperkt_het_aantal(zoek_client: AsyncClient) -> None:
    """k werkt door tot in de retriever."""
    response = await zoek_client.get("/api/search", params={"q": "de", "k": 1})

    assert response.status_code == 200
    assert len(response.json()["results"]) == 1


async def test_search_zonder_retriever_is_503(lege_client: AsyncClient) -> None:
    """Zonder retriever in ``app.state`` is het een 503, geen 500."""
    response = await lege_client.get("/api/search", params={"q": "spreidingswet"})

    assert response.status_code == 503
    assert response.json()["detail"] == "Retrieval is niet geconfigureerd."


async def test_source_geeft_de_chunk(zoek_client: AsyncClient) -> None:
    """``/api/sources/{id}`` geeft tekst en metadata van precies die chunk."""
    response = await zoek_client.get(f"/api/sources/{CHUNK_KLIMAAT}")

    assert response.status_code == 200
    body = response.json()
    assert body["chunk_id"] == str(CHUNK_KLIMAAT)
    assert body["tekst"] == "Het klimaatbeleid verdient haast."
    assert body["metadata"]["spreker_naam"] == "Jan de Vries"
    assert body["metadata"]["vergadering_id"] == str(VERGADERING_TWEE)


async def test_source_onbekend_is_404(zoek_client: AsyncClient) -> None:
    """Een onbekend chunk-id is een 404."""
    response = await zoek_client.get("/api/sources/cccccccc-0000-0000-0000-000000000009")

    assert response.status_code == 404
    assert response.json()["detail"] == "Chunk niet gevonden."


async def test_source_ongeldig_id_is_422(zoek_client: AsyncClient) -> None:
    """Een pad dat geen UUID is, is ongeldige invoer."""
    response = await zoek_client.get("/api/sources/geen-uuid")

    assert response.status_code == 422


async def test_sprekers_geeft_suggesties(zoek_client: AsyncClient) -> None:
    """De autocomplete geeft naam, fractie en aantal chunks."""
    response = await zoek_client.get("/api/sprekers", params={"q": "wil"})

    assert response.status_code == 200
    assert response.json() == {
        "sprekers": [{"naam": "Geert Wilders", "fractie": "PVV", "aantal": 1}]
    }


async def test_sprekers_respecteert_limit(zoek_client: AsyncClient) -> None:
    """De limit begrenst het aantal suggesties."""
    response = await zoek_client.get("/api/sprekers", params={"q": "a", "limit": 1})

    assert response.status_code == 200
    assert len(response.json()["sprekers"]) == 1


@pytest.mark.parametrize("params", [{"q": ""}, {"q": "  "}, {}])
async def test_sprekers_zonder_q_is_422(zoek_client: AsyncClient, params: dict[str, str]) -> None:
    """Zonder zoekterm is er niets te suggereren."""
    response = await zoek_client.get("/api/sprekers", params=params)

    assert response.status_code == 422


async def test_stats_telt_het_corpus(zoek_client: AsyncClient) -> None:
    """De tellingen komen uit de retriever, niet uit de omgeving."""
    response = await zoek_client.get("/api/stats")

    assert response.status_code == 200
    assert response.json() == {
        "vergaderingen": 2,
        "chunks": 3,
        "sprekers": 3,
        "van": "2024-01-15",
        "tot": "2025-02-01",
        "geembed": 0,
    }


async def test_stats_zonder_retriever_is_503(lege_client: AsyncClient) -> None:
    """Zonder retriever zijn er geen statistieken, en dat is een 503."""
    response = await lege_client.get("/api/stats")

    assert response.status_code == 503
    assert response.json()["detail"] == "Retrieval is niet geconfigureerd."


class _AlleenZoeker:
    """Retriever zonder sprekerzoek of statistieken."""

    async def search(
        self, query: str, *, k: int = 50, filters: Filters | None = None
    ) -> list[ScoredChunk]:
        """Deze nepzoeker vindt nooit iets."""
        return []

    async def get_source(self, chunk_id: UUID) -> SourceChunk | None:
        """Deze nepzoeker kent geen chunks."""
        return None


@pytest.fixture
async def beperkte_client() -> AsyncIterator[AsyncClient]:
    """Client met een retriever die alleen ``search`` en ``get_source`` kent."""
    app = _app(None)
    app.state.retriever = _AlleenZoeker()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_sprekers_zonder_ondersteuning_is_503(beperkte_client: AsyncClient) -> None:
    """Een retriever zonder ``sprekers_suggestie`` geeft 503, geen AttributeError."""
    response = await beperkte_client.get("/api/sprekers", params={"q": "wilders"})

    assert response.status_code == 503
    assert response.json()["detail"] == "Sprekerzoek is niet geconfigureerd."


async def test_stats_zonder_ondersteuning_is_503(beperkte_client: AsyncClient) -> None:
    """Een retriever zonder ``statistieken`` geeft 503, geen AttributeError."""
    response = await beperkte_client.get("/api/stats")

    assert response.status_code == 503
    assert response.json()["detail"] == "Statistieken zijn niet geconfigureerd."


async def test_search_werkt_met_een_beperkte_retriever(beperkte_client: AsyncClient) -> None:
    """``search`` en ``get_source`` zijn genoeg voor de zoek- en bronroute."""
    zoek = await beperkte_client.get("/api/search", params={"q": "spreidingswet"})
    bron = await beperkte_client.get(f"/api/sources/{CHUNK_FTS}")

    assert zoek.status_code == 200
    assert zoek.json() == {"results": []}
    assert bron.status_code == 404


async def test_memory_retriever_volgt_de_filters() -> None:
    """De in-memory retriever past dezelfde harde filters toe als Postgres."""
    retriever = InMemoryRetriever(_chunks())
    resultaat: Sequence[ScoredChunk] = await retriever.search(
        "klimaatbeleid", filters=Filters(fractie="PVV")
    )

    assert resultaat == []


def test_memory_retriever_voldoet_aan_de_protocollen() -> None:
    """De in-memory retriever past waar de routes een retriever verwachten."""
    retriever: Retriever = InMemoryRetriever(_chunks())

    assert isinstance(retriever, SprekerZoeker)
    assert isinstance(retriever, StatistiekBron)
