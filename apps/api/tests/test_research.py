"""Research must distinguish the selected proposal from local law and draft language."""

import asyncio
import json
from datetime import date
from uuid import uuid4

import httpx
import pytest
import respx

from nl_wetten_ingest import KamerClient, Paper, Publication
from wetvia.answer import ResearchPipeline
from wetvia.api import create_app
from wetvia.api.deps import HealthContext
from wetvia.llm.adapters.catalog import ModelCatalog
from wetvia.llm.adapters.fake import FakeProvider
from wetvia.retrieval import ScoredChunk, SourceDocument, SourceMetadata
from wetvia.retrieval.testing import FakeRetriever

DAY = date(2026, 12, 1)
TEXT = "Synthetische passage over een beleidskeuze."
LAW = "Synthetisch fragment uit de lokale index."
PAPER = Paper(Publication("kst-36571-2", "Testdocument", "Voorstel van wet", DAY), TEXT)


def reply(*evidence, text="De beleidskeuze staat in het document."):
    return json.dumps(
        {
            "punten": [
                {
                    "tekst": text,
                    "bewijs": [{"label": key, "citaat": quote} for key, quote in evidence],
                }
            ],
            "concept": "Concepttekst voor controle.",
        }
    )


def law_hit():
    meta = SourceMetadata(
        bwb_id="fixture",
        regeling_titel="Test",
        artikel="fixture",
        lid=None,
        onderdeel=None,
        opschrift=None,
        kop_pad="",
        bron_url="https://wetten.overheid.nl/",
        toestand_url="",
        geldig_vanaf=DAY,
        geldig_tot=None,
        status="geldend",
        artikel_status="geldend",
    )
    return ScoredChunk(SourceDocument(uuid4(), LAW, meta), 0.02)


@pytest.mark.parametrize(
    "bad",
    [
        reply(("K7", TEXT)),
        reply(("K1", "Deze passage is niet opgehaald.")),
        reply(("K1", TEXT), text="Onbewezen bedrag van 500 euro."),
    ],
)
def test_unverified_finding_never_unlocks_draft(bad):
    pipeline = ResearchPipeline(FakeRetriever(), FakeProvider([bad]), 0.01)
    result = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "wetsvoorstel"))
    assert not result.punten and not result.concept
    assert result.internet_gebruikt and "Onvoldoende" in result.meldingen[-1]


def test_comparison_requires_both_evidence_types_and_never_shows_a_draft():
    provider = FakeProvider([reply(("K1", TEXT)), reply(("K1", TEXT), ("W1", LAW))])
    retriever = FakeRetriever([law_hit()])
    pipeline = ResearchPipeline(retriever, provider, 0.01)
    first = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "vergelijk"))
    assert not first.punten
    second = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "vergelijk"))
    assert len(second.punten) == 1 and not second.concept
    assert [s.soort for s in second.bronnen] == ["Voorstel van wet", "Geldend recht"]
    assert retriever.search_calls[0][1] == DAY


def test_future_or_missing_papers_never_reach_model():
    provider = FakeProvider([])
    pipeline = ResearchPipeline(FakeRetriever(), provider, 0.01)
    for papers in ([], [PAPER]):
        result = asyncio.run(pipeline.analyse(papers, "Test", date(2025, 1, 1), "uitleg"))
        assert not result.punten and not result.bronnen
    assert not provider.calls


def test_explicit_consent_is_checked_before_any_external_call():
    class Client(KamerClient):
        def __init__(self):
            super().__init__()
            self.calls = []

        async def papers(self, identifier, as_of):
            self.calls.append((identifier, as_of))
            return [PAPER]

    async def exercise():
        client = Client()
        provider = FakeProvider([reply(("K1", TEXT))])
        app = create_app(
            HealthContext("test", None),
            kamer=client,
            research_pipelines={"cloud": ResearchPipeline(FakeRetriever(), provider, 0.01)},
        )
        body = {
            "peildatum": str(DAY),
            "mode": "cloud",
            "vraag": "Interne vraag",
            "taak": "beslisnota",
            "identifier": PAPER.publication.identifier,
        }
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            path = "/api/kamer/analyse"
            for internet in ({}, {"internet": False}, {"internet": 1}, {"internet": 1.0}):
                assert (await api.post(path, json=body | internet)).status_code == 422
            body["internet"] = True
            assert (await api.post(path, json=body)).status_code == 403
            for consent in ("yes", "true", 1):
                invalid = body | {"cloud_toestemming": consent}
                assert (await api.post(path, json=invalid)).status_code == 422
            body["cloud_toestemming"] = True
            assert (await api.post(path, json=body | {"mode": "local"})).status_code == 503
            assert (await api.post(path, json=body | {"messages": []})).status_code == 422
            assert not client.calls and not provider.calls
            response = await api.post(path, json=body)
            assert response.status_code == 200 and response.json()["concept"]
            assert client.calls == [(PAPER.publication.identifier, DAY)]
            assert "Interne vraag" in provider.calls[0][0][-1]["content"]
            assert response.headers["cache-control"] == "no-store"
            app.state.kamer = None
            assert (await api.post(path, json=body)).status_code == 503

    asyncio.run(exercise())


def test_model_discovery_is_explicit_and_never_returns_credentials():
    async def exercise():
        app = create_app(
            HealthContext("test", None),
            catalogs={
                "local": ModelCatalog("http://localhost:11434", "test"),
                "cloud": ModelCatalog("https://api.mistral.ai/v1", "test", "secret-test"),
            },
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            with respx.mock:
                local = respx.get("http://localhost:11434/api/tags").respond(
                    json={"models": [{"name": "test"}, {"name": "test"}, {}]}
                )
                cloud = respx.get("https://api.mistral.ai/v1/models").respond(
                    json={"data": [{"id": "cloud-model"}]}
                )
                assert (await api.get("/api/models/local")).json()["models"] == ["test"]
                assert not cloud.called and "authorization" not in local.calls[0].request.headers
                response = await api.get("/api/models/cloud")
                assert "secret-test" not in response.text
                assert response.json()["models"] == ["cloud-model"]
                cloud.respond(500, text="secret-test")
                failed = await api.get("/api/models/cloud")
                assert failed.status_code == 502 and "secret-test" not in failed.text

    asyncio.run(exercise())


def test_provider_failure_preserves_online_sources_without_unverified_text():
    pipeline = ResearchPipeline(FakeRetriever(), FakeProvider([]), 0.01)
    result = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "beslisnota"))
    assert not result.punten and not result.concept
    assert result.bronnen[0].url == PAPER.publication.url
    assert "model" in result.meldingen[-1]


@pytest.mark.parametrize("concept", ["Onbewezen bedrag van 500 euro.", "Zie https://example.org"])
def test_unverified_draft_details_do_not_hide_verified_findings(concept):
    draft = json.loads(reply(("K1", TEXT)))
    draft["concept"] = concept
    pipeline = ResearchPipeline(FakeRetriever(), FakeProvider([json.dumps(draft)]), 0.01)
    result = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "beslisnota"))
    assert result.punten and not result.concept
    assert "Concept weggelaten" in result.meldingen[-1]
