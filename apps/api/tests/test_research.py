"""Research must distinguish the selected proposal from local law and draft language."""

import asyncio
import json
from datetime import date
from uuid import uuid4

import httpx
import pytest
import respx

from nl_wetten_ingest import Dossier, DossierEdge, DossierNode, KamerClient, Paper, Publication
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


def test_dossier_route_requires_consent_and_excludes_question_and_history():
    calls = []

    def handler(req):
        calls.append(req.url)
        if req.url.path == "/sru":
            return httpx.Response(
                200,
                text="""<root><numberOfRecords>1</numberOfRecords>
                <originalData><identifier>kst-36571-2</identifier>
                <creator>Tweede Kamer der Staten-Generaal</creator>
                <available>2025-01-01</available><dossiertitel>Test</dossiertitel>
                <dossiernummer>36571</dossiernummer><documenttitel>Voorstel van wet</documenttitel>
                </originalData></root>""",
            )
        return httpx.Response(503)

    async def exercise():
        app = create_app(
            HealthContext("test", None), kamer=KamerClient(transport=httpx.MockTransport(handler))
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            path = "/api/kamer/dossier"
            body = {"peildatum": str(DAY), "identifier": "kst-36571-2", "internet": True}
            for override in (
                {"internet": 1},
                {"internet": False},
                {"vraag": "Intern"},
                {"messages": []},
                {"identifier": "https://example.test"},
            ):
                assert (await api.post(path, json=body | override)).status_code == 422
            assert not calls
            response = await api.post(path, json=body)
            assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
            assert response.json()["internet_gebruikt"] and len(response.json()["meldingen"]) == 2
            assert (
                await api.post(path, json=body | {"peildatum": "2020-01-01"})
            ).status_code == 404
            app.state.kamer = None
            assert (await api.post(path, json=body)).status_code == 503

    asyncio.run(exercise())


def test_dossier_analysis_only_accepts_complete_selected_records_and_renders_votes_directly():
    pub = PAPER.publication
    url = pub.url
    graph = Dossier(
        "36571",
        "Test",
        pub.identifier,
        DAY,
        [
            DossierNode(pub.identifier, "voorstel", pub.kind, DAY, url, ""),
            DossierNode("kst-36571-10", "amendement", "Amendement", DAY, url, ""),
            DossierNode("vote", "stemming", "Aangenomen", DAY, url, ""),
            DossierNode("other", "stemming", "Verworpen", DAY, url, ""),
        ],
        [
            DossierEdge(pub.identifier, "kst-36571-10", "zelfde dossier", url),
            DossierEdge(pub.identifier, "vote", "uitslag Tweede Kamer", url),
            DossierEdge("kst-36571-10", "other", "uitslag Tweede Kamer", url),
        ],
        [],
    )
    line = "kst-36571-2 · zelfde dossier · kst-36571-10 · Amendement · 2026-12-01"
    text = "kst-36571-2 hoort bij hetzelfde dossier als kst-36571-10."
    provider = FakeProvider(
        [
            reply(("D2", line), text=text),
            reply(("D2", line[:-2]), text=text),
            reply(("D2", line), text="kst-36571-2 is verworpen."),
            reply(("D2", line), text="kst-36571-2 vervangt kst-36571-57."),
            reply(("K1", TEXT), text=text),
        ]
    )
    pipeline = ResearchPipeline(FakeRetriever(), provider, 0.01)
    for count in (2, 1, 1, 1, 1):
        result = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "dossier", graph=graph))
        assert not result.concept and len(result.punten) == count
        assert result.punten[0].tekst == "Tweede Kamer · kst-36571-2 · 2026-12-01 · Aangenomen"
        if count == 2:
            assert result.punten[1].tekst == text
        assert "Verworpen" not in provider.calls[-1][0][-1]["content"]
        assert "Aangenomen" not in provider.calls[-1][0][-1]["content"]
    with pytest.raises(ValueError):
        asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "dossier"))


@pytest.mark.parametrize(
    ("text", "accepted"),
    [
        ("kst-36571-2 verwijst naar BWBR0004627 op 2026-12-01.", True),
        ("kst-36571-2 verwijst naar BWBR0004627 op 2035-01-01.", False),
        ("kst-36571-2 verwijst naar BWBR0004627 op 01-01-2035.", False),
        ("kst-36571-2 verwijst naar BWBR0004627 op 1 januari 2035.", False),
        ("kst-36571-2 verwijst naar BWBR0041297.", False),
    ],
)
def test_dossier_checks_dates_and_law_ids_against_the_cited_record(text, accepted):
    pub = PAPER.publication
    graph = Dossier(
        "36571",
        "Test",
        pub.identifier,
        DAY,
        [
            DossierNode(pub.identifier, "voorstel", pub.kind, DAY, pub.url, ""),
            DossierNode("BWBR0004627", "wet", "BWBR0004627", None, pub.url, ""),
        ],
        [DossierEdge(pub.identifier, "BWBR0004627", "verwijst naar", pub.url)],
        [],
    )
    line = "kst-36571-2 · verwijst naar · wet · BWBR0004627 · 2026-12-01"
    provider = FakeProvider([reply(("D1", line), text=text)])
    pipeline = ResearchPipeline(FakeRetriever(), provider, 0.01)
    result = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "dossier", graph=graph))
    assert bool(result.punten) is accepted


@pytest.mark.parametrize(
    "unsupported",
    [
        "Dit voorstel is aangenomen.",
        "Datum 12 december 2038.",
        "Zie kst-12345-2.",
        "Raadpleeg www.example.invalid.",
    ],
)
def test_no_status_or_record_fabrication_even_with_real_quote(unsupported):
    provider = FakeProvider([reply(("K1", TEXT), text=unsupported)])
    pipeline = ResearchPipeline(FakeRetriever(), provider, 0.01)
    result = asyncio.run(pipeline.analyse([PAPER], "Test", DAY, "beslisnota"))
    assert not result.punten and not result.concept
