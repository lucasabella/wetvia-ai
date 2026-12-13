"""The application review is stateless, bounded and separate from advice and model prompts."""

import asyncio
import json
from dataclasses import replace
from datetime import date
from uuid import uuid4

import httpx
import pytest

from wetvia.answer import DocumentRequest, review_documents
from wetvia.api import create_app
from wetvia.api.deps import HealthContext
from wetvia.retrieval import SourceDocument, SourceMetadata
from wetvia.retrieval.testing import FakeRetriever

DAY = date(2026, 12, 13)
# Omgevingsregeling, artikel 7.6 as displayed on the date above.
COST = SourceDocument(
    uuid4(),
    "Bij een aanvraag wordt een opgave van de bouwkosten verstrekt.",
    SourceMetadata(
        "BWBR0045528",
        "Omgevingsregeling",
        "7.6",
        None,
        None,
        "(bouwactiviteit: algemene aanvraagvereisten)",
        "Hoofdstuk 7",
        "https://wetten.overheid.nl/BWBR0045528/2026-12-13#Hoofdstuk7_Artikel7.6",
        "",
        DAY,
        None,
        "geldend",
        "geldend",
    ),
)
REQUEST = DocumentRequest(activiteit="technische_bouwactiviteit", peildatum=DAY)


def test_control_points_are_bound_to_actual_source_text_and_date():
    source = FakeRetriever(sources=[COST])
    result = asyncio.run(review_documents(source, REQUEST))
    (item,) = result.punten
    assert item.bron_id == COST.chunk_id and item.citaat == COST.tekst
    assert "bouwkosten" in item.actie
    assert not item.bekeken and result.volgende_stap == item.id
    assert result.selectie.ontbrekende_artikelen
    viewed = REQUEST.model_copy(update={"bekeken": [item.id]})
    after = asyncio.run(review_documents(source, viewed))
    assert after.volgende_stap is None and after.punten[0].bekeken
    assert asyncio.run(review_documents(source, REQUEST)) == result
    for changes in [
        {"bekeken": [item.id, item.id]},
        {"activiteit": "algemeen"},
        {"peildatum": date(2026, 12, 14)},
    ]:
        with pytest.raises(ValueError):
            asyncio.run(review_documents(source, viewed.model_copy(update=changes)))

    altered = FakeRetriever(sources=[replace(COST, tekst=COST.tekst + "\nTest")])
    current = asyncio.run(review_documents(altered, REQUEST))
    assert current.punten[0].id != item.id and "bouwkosten" not in current.punten[0].actie
    with pytest.raises(ValueError):
        asyncio.run(review_documents(altered, viewed))


def test_document_control_no_source_no_checked_steps():
    result = asyncio.run(review_documents(FakeRetriever(), REQUEST))
    assert result.punten == [] and result.volgende_stap is None
    assert "7.6" in result.selectie.ontbrekende_artikelen
    assert "7.12" not in result.selectie.ontbrekende_artikelen


def test_private_chat_actions_share_the_checklists_without_using_a_provider():
    app = create_app(HealthContext("test", None), retriever=FakeRetriever(sources=[COST]))
    message = {"messages": [{"role": "user", "content": "Mijn volgende stap?"}]}
    documents = REQUEST.model_dump(mode="json")
    plan = {"route": "dakkapel", "uitkomst": "aanvraag", "afgerond": ["dak"]}

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            path = "/api/vergunning/documenten"
            for key, body, url in [
                ("documenten", documents, path),
                ("stappenplan", plan, "/api/stappenplan"),
            ]:
                response = await api.post(url, json=body)
                assert (
                    response.status_code == 200 and response.headers["cache-control"] == "no-store"
                )
                chat = await api.post("/api/chat", json=message | {key: body})
                assert chat.status_code == 200 and chat.headers["cache-control"] == "no-store"
                events = [
                    json.loads(s[6:]) for s in chat.text.splitlines() if s.startswith("data: ")
                ]
                assert [e["type"] for e in events] == ["sources", "answer", "done"]
                assert events[0]["sources"] == []
                assert events[1][key] == response.json()
                assert events[1]["answer"]["status"] == "onzeker"
                assert events[1]["answer"]["vervolgstappen"]
            for change in [
                {"bekeken": ["a" * 24]},
                {"bekeken": ["vrije tekst"]},
                {"document": "bestand"},
                {"email": "test@example.com"},
            ]:
                assert (await api.post(path, json=documents | change)).status_code == 422
            for change in [
                {"documenten": documents, "stappenplan": plan},
                {"documenten": documents, "peildatum": "2025-01-02"},
                {"stappenplan": plan | {"afgerond": ["onbekend"]}},
            ]:
                assert (await api.post("/api/chat", json=message | change)).status_code == 422
            app.state.retriever = None
            assert (await api.post(path, json=documents)).status_code == 503
            chat = await api.post("/api/chat", json=message | {"documenten": documents})
            assert chat.status_code == 503

    asyncio.run(exercise())
