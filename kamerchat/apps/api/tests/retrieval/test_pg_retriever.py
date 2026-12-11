"""De Postgres-adapter tegen een echte database.

Deze tests slaan zichzelf over als er geen database bereikbaar is (zie
``conftest.py``). Ze zetten hun eigen vergadering met drie chunks neer en ruimen
die daarna weer op, zodat ze niet van de inhoud van het corpus afhangen.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from kamerchat.embeddings.ports import EmbedKind
from kamerchat.retrieval.adapters import SprekerZoeker, StatistiekBron
from kamerchat.retrieval.adapters.pg import PgRetriever, _diversify
from kamerchat.retrieval.ports import (
    ChunkMetadata,
    Filters,
    Retriever,
    ScoredChunk,
    SourceChunk,
)

Seed = Mapping[str, SourceChunk]


def test_voldoet_aan_de_protocollen(pg_retriever: PgRetriever) -> None:
    """De adapter past waar de poorten en de routes hem verwachten."""
    retriever: Retriever = pg_retriever
    zoeker: SprekerZoeker = pg_retriever
    bron: StatistiekBron = pg_retriever

    assert retriever is pg_retriever
    assert isinstance(zoeker, SprekerZoeker)
    assert isinstance(bron, StatistiekBron)


async def test_fts_trefwoord_wordt_gevonden(pg_retriever: PgRetriever, seed: Seed) -> None:
    """Een woord dat alleen in één chunk staat, komt via de FTS-tak bovenaan."""
    treffers = await pg_retriever.search("spreidingswet", k=5)

    assert treffers, "de FTS-tak leverde niets op"
    beste = treffers[0]
    assert beste.source.chunk_id == seed["fts"].chunk_id
    assert beste.score > 0
    assert beste.source.metadata.spreker_naam == "Geert Wilders"
    assert beste.source.metadata.spreker_fractie == "PVV"
    assert beste.source.metadata.vergadering_id == seed["fts"].metadata.vergadering_id
    assert beste.source.metadata.vergadering_titel == "Testvergadering over asiel en klimaat"
    assert beste.source.metadata.bron_url == "https://example.invalid/verslag"
    assert beste.source.metadata.datum == date(2024, 1, 15)


async def test_vector_hit_komt_ook_binnen(pg_retriever: PgRetriever, seed: Seed) -> None:
    """Een query zonder FTS-treffer vindt de chunk via de vectorrank."""
    treffers = await pg_retriever.search("zonneenergie", k=5)

    assert treffers, "de vectortak leverde niets op"
    beste = treffers[0]
    assert beste.source.chunk_id == seed["vector"].chunk_id
    assert beste.source.metadata.spreker_naam == "Jan de Vries"
    # Alleen de vectorrank telt hier: precies 1/61.
    assert beste.score == pytest.approx(1 / 61)
    assert beste.top_cosine is not None
    assert beste.top_cosine == pytest.approx(1.0, abs=1e-6)


async def test_top_cosine_is_1_min_de_cosinusafstand(pg_retriever: PgRetriever, seed: Seed) -> None:
    """De orthogonale vector geeft afstand 1 en dus top_cosine 0."""
    treffers = await pg_retriever.search("zonneenergie", k=5)
    per_id = {treffer.source.chunk_id: treffer for treffer in treffers}

    andere = per_id[seed["fts"].chunk_id]
    assert andere.top_cosine is not None
    assert andere.top_cosine == pytest.approx(0.0, abs=1e-6)


async def test_fractiefilter_is_hard(pg_retriever: PgRetriever, seed: Seed) -> None:
    """Binnen de fractie blijven werkt, en de FTS-treffer buiten de fractie valt af."""
    binnen = await pg_retriever.search("spreidingswet", k=5, filters=Filters(fractie="PVV"))
    assert [treffer.source.chunk_id for treffer in binnen] == [seed["fts"].chunk_id]

    buiten = await pg_retriever.search("spreidingswet", k=5, filters=Filters(fractie="VVD"))
    ids = {treffer.source.chunk_id for treffer in buiten}
    assert seed["fts"].chunk_id not in ids
    assert all(t.source.metadata.spreker_fractie == "VVD" for t in buiten)


async def test_soortfilter_is_hard(pg_retriever: PgRetriever, seed: Seed) -> None:
    """Het vergaderingtype filtert in beide CTE's mee."""
    plenair = await pg_retriever.search(
        "spreidingswet", k=5, filters=Filters(vergadering_soort="Plenair")
    )
    assert seed["fts"].chunk_id in {treffer.source.chunk_id for treffer in plenair}

    commissie = await pg_retriever.search(
        "spreidingswet", k=5, filters=Filters(vergadering_soort="Commissie")
    )
    assert commissie == []


def _tijd_begin(chunk: SourceChunk) -> datetime:
    """Het begintijdstip van een testchunk; die heeft de seed altijd gezet."""
    assert chunk.metadata.tijd_begin is not None
    return chunk.metadata.tijd_begin


async def test_datumfilter_werkt_inclusief(pg_retriever: PgRetriever, seed: Seed) -> None:
    """``van`` en ``tot`` zijn inclusief en gelden voor elke tak."""
    na_de_eerste = await pg_retriever.search(
        "zonneenergie", k=5, filters=Filters(van=date(2024, 2, 1))
    )
    ids = {treffer.source.chunk_id for treffer in na_de_eerste}
    assert seed["fts"].chunk_id not in ids
    grens = datetime(2024, 2, 1, tzinfo=UTC)
    assert all(_tijd_begin(t.source) >= grens for t in na_de_eerste)

    tot_de_eerste = await pg_retriever.search(
        "zonneenergie", k=5, filters=Filters(tot=date(2024, 1, 15))
    )
    assert [treffer.source.chunk_id for treffer in tot_de_eerste] == [seed["fts"].chunk_id]


async def test_sprekerfilter_werkt_met_pg_trgm(pg_retriever: PgRetriever, seed: Seed) -> None:
    """Een achternaam matcht via de trigrammen op ``spreker_zoek``."""
    treffers = await pg_retriever.search("spreidingswet", k=5, filters=Filters(spreker="Wilders"))

    assert [treffer.source.chunk_id for treffer in treffers] == [seed["fts"].chunk_id]

    timmermans = await pg_retriever.search(
        "spreidingswet", k=5, filters=Filters(spreker="Timmermans")
    )
    ids = {treffer.source.chunk_id for treffer in timmermans}
    assert seed["fts"].chunk_id not in ids
    assert all(t.source.metadata.spreker_naam == "Frans Timmermans" for t in timmermans)


async def test_k_beperkt_het_aantal_treffers(pg_retriever: PgRetriever, seed: Seed) -> None:
    """De knip naar k gebeurt na de fusie en de diversiteitsfilter."""
    assert await pg_retriever.search("zonneenergie", k=0) == []
    assert await pg_retriever.search("   ", k=5) == []

    een = await pg_retriever.search("zonneenergie", k=1)
    drie = await pg_retriever.search("zonneenergie", k=3)

    assert len(een) == 1
    assert 1 <= len(drie) <= 3


async def test_zoeken_is_deterministisch(pg_retriever: PgRetriever, seed: Seed) -> None:
    """Twee keer dezelfde vraag geeft dezelfde volgorde en scores."""
    eerste = await pg_retriever.search("asielopvang", k=5)
    tweede = await pg_retriever.search("asielopvang", k=5)

    assert [(t.source.chunk_id, t.score) for t in eerste] == [
        (t.source.chunk_id, t.score) for t in tweede
    ]


async def test_get_source_geeft_metadata(pg_retriever: PgRetriever, seed: Seed) -> None:
    """``get_source`` haalt precies die chunk op, met alle broncontext."""
    chunk = await pg_retriever.get_source(seed["vector"].chunk_id)

    assert chunk is not None
    assert chunk.tekst == seed["vector"].tekst
    assert chunk.metadata.spreker_naam == "Jan de Vries"
    assert chunk.metadata.spreker_fractie == "VVD"
    assert chunk.metadata.vergadering_id == seed["vector"].metadata.vergadering_id
    assert chunk.metadata.vergadering_soort == "Plenair"
    assert chunk.metadata.tijd_begin is not None


async def test_get_source_onbekend_id_geeft_none(pg_retriever: PgRetriever) -> None:
    """Een onbekend id is geen fout maar ``None``."""
    assert await pg_retriever.get_source(uuid4()) is None


async def test_sprekers_suggestie(pg_retriever: PgRetriever, seed: Seed) -> None:
    """De autocomplete vindt de spreker op achternaam, met fractie en aantal."""
    suggesties = await pg_retriever.sprekers_suggestie("Wilders", limit=5)

    per_naam = {suggestie.naam: suggestie for suggestie in suggesties}
    assert "Geert Wilders" in per_naam
    assert per_naam["Geert Wilders"].fractie == "PVV"
    assert per_naam["Geert Wilders"].aantal >= 1
    assert await pg_retriever.sprekers_suggestie("   ") == []


async def test_statistieken_tellen(pg_retriever: PgRetriever, seed: Seed) -> None:
    """De tellingen zien in elk geval onze eigen vergadering en chunks."""
    statistieken = await pg_retriever.statistieken()

    assert statistieken.vergaderingen >= 1
    assert statistieken.chunks >= 3
    assert statistieken.geembed >= 3
    assert statistieken.van is not None
    assert statistieken.tot is not None
    assert statistieken.van <= date(2024, 1, 15) <= statistieken.tot
    assert statistieken.laatste_verwerkt_op is not None


async def test_embedder_met_verkeerde_breedte_faalt() -> None:
    """Een vector met de verkeerde lengte is een duidelijke fout, geen DB-fout."""

    class KleineEmbedder:
        @property
        def model(self) -> str:
            return "klein"

        @property
        def dimension(self) -> int:
            return 1024

        async def embed(self, texts: Sequence[str], *, kind: EmbedKind) -> list[list[float]]:
            assert kind == "query"
            return [[0.1, 0.2, 0.3] for _ in texts]

    # Geen verbinding nodig: de controle op de breedte gaat vóór de query.
    engine = create_async_engine("postgresql+psycopg://")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    retriever = PgRetriever(factory, KleineEmbedder())

    with pytest.raises(RuntimeError, match="dimensies"):
        await retriever.search("spreidingswet")
    await engine.dispose()


def _gescoord(chunk_id: UUID, spreker: str | None, vergadering: UUID, score: float) -> ScoredChunk:
    """Een gescoorde chunk met alleen de velden die de diversiteitsfilter raakt."""
    return ScoredChunk(
        source=SourceChunk(
            chunk_id=chunk_id,
            tekst="test",
            metadata=ChunkMetadata(
                vergadering_id=vergadering,
                vergadering_titel="Test",
                datum=date(2024, 1, 15),
                vergadering_soort="Plenair",
                publicatiestatus="Gecorrigeerd",
                bron_url="https://example.invalid/verslag",
                spreker_naam=spreker,
            ),
        ),
        score=score,
    )


def test_diversiteit_max_drie_per_spreker() -> None:
    """Niet meer dan drie chunks van dezelfde spreker, als er alternatieven zijn."""
    een = UUID("dddddddd-0000-0000-0000-000000000001")
    twee = UUID("dddddddd-0000-0000-0000-000000000002")
    kandidaten = [_gescoord(uuid4(), "Geert Wilders", een, 1.0 - i / 100) for i in range(5)]
    kandidaten += [_gescoord(uuid4(), f"Kamerlid {i}", twee, 0.5 - i / 100) for i in range(2)]

    gekozen = _diversify(kandidaten, 5)

    assert len(gekozen) == 5
    namen = Counter(chunk.source.metadata.spreker_naam for chunk in gekozen)
    assert namen["Geert Wilders"] == 3


def test_diversiteit_max_vier_per_vergadering() -> None:
    """Niet meer dan vier chunks uit dezelfde vergadering."""
    een = UUID("dddddddd-0000-0000-0000-000000000001")
    twee = UUID("dddddddd-0000-0000-0000-000000000002")
    kandidaten = [_gescoord(uuid4(), f"Kamerlid {i}", een, 1.0 - i / 100) for i in range(6)]
    kandidaten += [_gescoord(uuid4(), f"Ander {i}", twee, 0.1 - i / 100) for i in range(2)]

    gekozen = _diversify(kandidaten, 6)

    assert len(gekozen) == 6
    per_vergadering = Counter(chunk.source.metadata.vergadering_id for chunk in gekozen)
    assert per_vergadering[een] == 4


def test_diversiteit_vult_aan_tot_k() -> None:
    """Blijft er na de filter te weinig over, dan wordt aangevuld tot k."""
    een = UUID("dddddddd-0000-0000-0000-000000000001")
    kandidaten = [_gescoord(uuid4(), "Geert Wilders", een, 1.0 - i / 100) for i in range(3)]

    gekozen = _diversify(kandidaten, 5)

    assert len(gekozen) == 3
    assert gekozen == kandidaten


def test_diversiteit_houdt_de_scorevolgorde() -> None:
    """Het eindresultaat staat op score, ook na het aanvullen."""
    een = UUID("dddddddd-0000-0000-0000-000000000001")
    twee = UUID("dddddddd-0000-0000-0000-000000000002")
    kandidaten = [_gescoord(uuid4(), "Wilders", een, 0.9), _gescoord(uuid4(), "Wilders", een, 0.8)]
    kandidaten += [_gescoord(uuid4(), "Wilders", twee, 0.7 - i / 100) for i in range(3)]

    gekozen = _diversify(kandidaten, 2)

    scores = [chunk.score for chunk in gekozen]
    assert scores == sorted(scores, reverse=True)
    assert len(gekozen) == 2
