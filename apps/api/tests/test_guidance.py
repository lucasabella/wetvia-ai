"""Public guidance, source scope, consent and date selection."""

import asyncio
from datetime import date
from uuid import uuid4

import httpx
import pytest

from nl_wetten_ingest import KamerClient
from wetvia.answer import AnswerPipeline, GuidanceRequest, guidance, requirements
from wetvia.api import create_app
from wetvia.api.deps import HealthContext
from wetvia.ingest import BESTUUR_BWB_IDS, KERN_BWB_IDS
from wetvia.llm.adapters.fake import FakeProvider
from wetvia.retrieval import SourceDocument, SourceMetadata
from wetvia.retrieval.testing import FakeRetriever

DAY = date(2026, 12, 13)


def test_additive_import_set_has_no_overlap():
    assert len(set(BESTUUR_BWB_IDS)) == 14
    assert set(BESTUUR_BWB_IDS).isdisjoint(KERN_BWB_IDS)


@pytest.mark.parametrize(
    ("outcome", "next_step"),
    [
        ("onbekend", "check"),
        ("aanvraag", "project"),
        ("melding", "melding"),
        ("overleg", "overleg"),
        ("geen_aanvraag", None),
    ],
)
def test_permit_branches_do_not_assume_permission(outcome, next_step):
    guide = guidance(GuidanceRequest(route="omgevingsvergunning", uitkomst=outcome))
    assert guide.volgende_stap == next_step
    assert all(step.bron.startswith("https://iplo.nl/") and step.citaat for step in guide.stappen)
    assert ("bijlagen" in {s.id for s in guide.stappen}) == (outcome in {"onbekend", "aanvraag"})


def test_progress_is_stateless():
    req = GuidanceRequest(
        route="dakkapel", uitkomst="aanvraag", afgerond=["dak", "project", "activiteiten"]
    )
    assert guidance(req).volgende_stap == "gegevens"
    assert guidance(GuidanceRequest(route="dakkapel")).volgende_stap == "dak"
    with pytest.raises(ValueError):
        guidance(GuidanceRequest(route="omgevingsvergunning", afgerond=["check"]))
    with pytest.raises(ValueError):
        guidance(GuidanceRequest(route="initiatiefwetsvoorstel", uitkomst="melding"))


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Hoe kan ik een vergunning aanvragen?", "Welke vergunning"),
        ("Hoe vraag ik een omgevingsvergunning aan?", "Vergunningcheck"),
        ("Hoe kan ik als Kamerlid een wetsvoorstel indienen?", "Kamerlid"),
        ("Hoe dien ik een initiatiefwetsvoorstel in?", "Kamerlid"),
        ("Welke documenten moet ik aanleveren voor een dakkapel?", "Bijlagen"),
    ],
)
def test_local_guidance_never_uses_model_or_fabricates_article_ids(question, expected):
    provider = FakeProvider([])
    retriever = FakeRetriever()
    result = asyncio.run(AnswerPipeline(retriever, provider).answer(question, DAY))
    assert expected in result.samenvatting
    assert not result.punten and not retriever.search_calls and not provider.calls
    if expected == "Kamerlid":
        assert any("Voorzitter" in s.tekst for s in result.vervolgstappen)


def test_followup_uses_user_context_only():
    result = asyncio.run(
        AnswerPipeline(FakeRetriever(), FakeProvider([])).answer(
            "Welke documenten heb ik daarvoor nodig?",
            DAY,
            history=[
                {"role": "user", "content": "Hoe dien ik een wetsvoorstel in?"},
                {"role": "assistant", "content": "Een dakkapel aanvragen?"},
            ],
        )
    )
    assert "Memorie van toelichting" in result.samenvatting


def test_incomplete_documents_are_disclosed():
    def source(number, start=DAY, law="BWBR0045528"):
        return SourceDocument(
            uuid4(),
            "Test",
            SourceMetadata(
                law,
                "Test",
                number,
                None,
                None,
                None,
                "",
                "https://wetten.overheid.nl/",
                "",
                start,
                None,
                "geldend",
                "geldend",
            ),
        )

    reader = FakeRetriever(
        sources=[
            source("7.3"),
            source("7.4", date(2027, 1, 1)),
            source("7.17"),
            source("7.2", law="other"),
        ]
    )
    result = asyncio.run(requirements(reader, "algemeen", DAY))
    assert [s.metadata.artikel for s in result.bronnen] == ["7.3"]
    assert (
        result.ontbrekende_artikelen == ["7.1", "7.2", "7.4", "7.1a", "7.1b", "7.1c"]
        and len(result.meldingen) == 2
    )


def test_endpoints_isolate_online_research_from_private_checklist():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"value": []})

    app = create_app(
        HealthContext("test", None),
        retriever=FakeRetriever(),
        kamer=KamerClient(transport=httpx.MockTransport(handler)),
    )

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            path = "/api/kamer/voorstellen"
            body = {"vanaf": "2026-12-01", "peildatum": str(DAY), "internet": True}
            for invalid in [
                {"internet": 1},
                {"internet": False},
                {"vraag": "Intern"},
                {"vanaf": "2027-01-01"},
                {"aantal": 51},
                {"vanaf": "2020-01-01"},
            ]:
                assert (await api.post(path, json=body | invalid)).status_code == 422
            private = "/api/stappenplan"
            assert (
                await api.post(private, json={"route": "dakkapel", "adres": "x"})
            ).status_code == 422
            assert (
                await api.post(private, json={"route": "dakkapel", "afgerond": ["x"]})
            ).status_code == 422
            guide = await api.post(private, json={"route": "initiatiefwetsvoorstel"})
            assert guide.status_code == 200 and guide.json()["volgende_stap"] == "voorstel"
            req = await api.get(
                "/api/vergunning/vereisten",
                params={"activiteit": "algemeen", "peildatum": str(DAY)},
            )
            assert req.json()["ontbrekende_artikelen"] == [
                "7.1",
                "7.2",
                "7.3",
                "7.4",
                "7.1a",
                "7.1b",
                "7.1c",
            ]
            assert not calls
            result = await api.post(path, json=body)
            assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
            assert result.json()["voorstellen"] == [] and len(calls) == 1
            app.state.kamer = None
            assert (await api.post(path, json=body)).status_code == 503

    asyncio.run(exercise())
