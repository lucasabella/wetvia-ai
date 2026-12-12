"""HTTP to provider contract, including fail-closed paths."""

import asyncio
import json
from dataclasses import replace
from datetime import date
from unittest.mock import AsyncMock

import httpx
import pytest
import respx
from test_search_api import _app, _source

from wetvia.answer import Evidence, Selection
from wetvia.bootstrap import get_ollama_provider
from wetvia.retrieval import ScoredChunk
from wetvia.retrieval.testing import FakeRetriever

BODY = {"vraag": "test question", "peildatum": "2026-10-31"}
QUOTE = _source().tekst


def post(app, body=BODY):
    async def send():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.post("/api/chat", json=body)

    return asyncio.run(send())


@respx.mock
def test_ollama_prompt_and_verified_response():
    retriever = FakeRetriever([ScoredChunk(_source(), 0.03)])
    app = _app(retriever)
    app.state.llm = get_ollama_provider(base_url="http://local.test", model="test")
    output = json.dumps({"selections": [{"number": 1, "quote": QUOTE}]})
    route = respx.post("http://local.test/api/chat").respond(json={"message": {"content": output}})
    response = post(app)
    assert response.status_code == 200
    assert response.json()["status"] == "gevonden"
    assert response.json()["selections"] == json.loads(output)["selections"]
    assert retriever.search_calls == [("test question", date(2026, 10, 31), 8, False, "hybrid")]
    prompt = json.loads(route.calls.last.request.content)
    assert json.loads(prompt["messages"][1]["content"])["passages"] == [
        {"nummer": 1, "tekst": QUOTE}
    ]


@pytest.mark.parametrize(
    "number,quote", [(0, QUOTE), (2, QUOTE), (1, QUOTE + "!"), (1, "omitted " * 4)]
)
def test_bad_citation_withholds_whole_selection(number, quote):
    source = replace(_source(), tekst=QUOTE + " " * 2300 + "omitted " * 4)
    app = _app(FakeRetriever([ScoredChunk(source, 0.03)]))
    app.state.llm = AsyncMock()
    app.state.llm.chat.return_value = Evidence(
        selections=[Selection(number=1, quote=QUOTE), Selection(number=number, quote=quote)]
    )
    result = post(app).json()
    assert result["status"] == "onzeker"
    assert result["rejected"] == 1
    assert not result["selections"]


def test_filters_before_generation():
    source = _source()
    hits = [
        ScoredChunk(replace(source, metadata=replace(source.metadata, **change)), 0.04)
        for change in [
            {"status": "vervallen"},
            {"artikel_status": "vervallen"},
            {"geldig_vanaf": date(2027, 1, 1)},
            {"geldig_tot": date(2026, 10, 30)},
        ]
    ]
    app = _app(FakeRetriever([*hits, ScoredChunk(source, 0.01)]))
    app.state.threshold = 0.02
    app.state.llm = AsyncMock()
    result = post(app).json()
    assert result["status"] == "onzeker"
    assert result["generation_ms"] is None
    assert result["sources"] == []
    app.state.llm.chat.assert_not_awaited()


def test_validation_and_provider_errors():
    app = _app(FakeRetriever([ScoredChunk(_source(), 0.03)]))
    assert post(app).status_code == 503
    app.state.llm = AsyncMock()
    assert post(app, {**BODY, "vraag": "   "}).status_code == 422
    app.state.llm.chat.side_effect = RuntimeError("private details")
    result = post(app)
    assert result.status_code == 503
    assert "private details" not in result.text
    app.state.llm.chat.side_effect = TimeoutError()
    assert post(app).status_code == 504
