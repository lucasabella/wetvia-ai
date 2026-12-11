"""Tests voor de OpenAI-compatibele adapter: mock-transport, dus geen netwerk."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from kamerchat.llm.adapters.openai_compat import (
    LlmApiError,
    LlmHttpError,
    OpenAICompatibleLlm,
)
from kamerchat.llm.ports import ChatMessage

Handler = Callable[[httpx.Request], httpx.Response]

BERICHTEN = [
    ChatMessage(role="system", content="Je bent een parlementair analist."),
    ChatMessage(role="user", content="Wat zei Wilders over asiel?"),
]
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"status": {"type": "string"}},
    "required": ["status"],
}


def _llm(client: httpx.AsyncClient) -> OpenAICompatibleLlm:
    """Adapter tegen het mock-transport, zonder wachttijd tussen pogingen."""
    return OpenAICompatibleLlm(
        "https://llm.test/v1",
        "test-model",
        "test-key",
        client=client,
        backoff_seconds=0.0,
    )


async def test_generate_json_stuurt_json_schema_mee() -> None:
    """Het schema gaat als strict ``json_schema`` naar de aanbieder."""
    gezien: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        gezien.append(json.loads(request.content))
        assert str(request.url) == "https://llm.test/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"status":"x"}'}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        resultaat = await _llm(client).generate_json(BERICHTEN, schema=SCHEMA)

    assert resultaat == '{"status":"x"}'
    verzoek = gezien[0]
    assert verzoek["model"] == "test-model"
    assert verzoek["temperature"] == 0.2
    assert verzoek["max_tokens"] == 1200
    assert verzoek["messages"] == [
        {"role": "system", "content": "Je bent een parlementair analist."},
        {"role": "user", "content": "Wat zei Wilders over asiel?"},
    ]
    assert verzoek["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "answer", "schema": SCHEMA, "strict": True},
    }


async def test_400_over_json_schema_valt_terug_op_json_object() -> None:
    """Kent de aanbieder geen strict schema, dan gaat het schema de prompt in."""
    gezien: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        gezien.append(body)
        if body["response_format"]["type"] == "json_schema":
            return httpx.Response(
                400,
                json={"error": {"message": "response_format json_schema is not supported"}},
            )
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        resultaat = await _llm(client).generate_json(BERICHTEN, schema=SCHEMA)

    assert resultaat == "{}"
    assert len(gezien) == 2
    assert gezien[1]["response_format"] == {"type": "json_object"}
    systeembericht = gezien[1]["messages"][0]
    assert systeembericht["role"] == "system"
    assert "Je bent een parlementair analist." in systeembericht["content"]
    assert "JSON-schema" in systeembericht["content"]
    assert json.dumps(SCHEMA, ensure_ascii=False, indent=2) in systeembericht["content"]


async def test_andere_400_geeft_geen_fallback() -> None:
    """Een 400 die niets met het schema te maken heeft, is gewoon een fout."""
    pogingen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        pogingen.append(1)
        return httpx.Response(400, json={"error": {"message": "model does not exist"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(LlmHttpError) as fout:
            await _llm(client).generate_json(BERICHTEN, schema=SCHEMA)

    assert fout.value.status_code == 400
    assert len(pogingen) == 1


async def test_retry_op_429_en_daarna_gelukt() -> None:
    """429 is tijdelijk: na backoff opnieuw proberen, max drie pogingen."""
    pogingen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        pogingen.append(1)
        if len(pogingen) < 3:
            return httpx.Response(429, json={"error": {"message": "rate limited"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        resultaat = await _llm(client).generate_text(BERICHTEN)

    assert resultaat == "ok"
    assert len(pogingen) == 3


async def test_drie_keer_5xx_geeft_een_fout() -> None:
    """Na drie mislukte pogingen stopt het en komt er een LLM-fout."""
    pogingen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        pogingen.append(1)
        return httpx.Response(503, text="dienst niet beschikbaar")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(LlmApiError):
            await _llm(client).generate_text(BERICHTEN)

    assert len(pogingen) == 3


async def test_transportfout_wordt_opnieuw_geprobeerd() -> None:
    """Een netwerkfout is ook tijdelijk; de tweede poging mag slagen."""
    pogingen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        pogingen.append(1)
        if len(pogingen) == 1:
            raise httpx.ConnectError("verbinding geweigerd")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        resultaat = await _llm(client).generate_text(BERICHTEN)

    assert resultaat == "ok"
    assert len(pogingen) == 2


async def test_generate_text_stuurt_geen_response_format() -> None:
    """Platte tekstvragen krijgen geen ``response_format`` mee."""
    gezien: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        gezien.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "tekst"}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        resultaat = await _llm(client).generate_text(BERICHTEN, max_tokens=400)

    assert resultaat == "tekst"
    assert "response_format" not in gezien[0]
    assert gezien[0]["max_tokens"] == 400


async def test_ontbrekende_content_is_een_fout() -> None:
    """Een leeg of onverwacht antwoord is geen antwoord."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": None}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(LlmApiError):
            await _llm(client).generate_text(BERICHTEN)

    assert len(calls) == 1


async def test_ping_is_true_als_models_bereikbaar_is() -> None:
    """De healthcheck vraagt ``/models`` op met een korte timeout."""
    paden: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paden.append(request.url.path)
        return httpx.Response(200, json={"data": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await _llm(client).ping() is True

    assert paden == ["/v1/models"]


async def test_ping_is_false_bij_een_foutstatus() -> None:
    """Een 500 is geen bereikbare LLM."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="kapot")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await _llm(client).ping() is False


async def test_ping_raist_nooit_bij_een_netwerkfout() -> None:
    """Ook een dode verbinding is gewoon ``False``, geen exception."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("geen netwerk")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await _llm(client).ping() is False
