"""OpenAI-compatibele LLM-adapter: Scaleway, Mistral, vLLM of OpenAI zelf.

De aanbieder krijgt ``response_format`` met een JSON-schema; ondersteunt hij dat
niet (HTTP 400 die naar ``json_schema`` wijst), dan vallen we terug op
``{"type": "json_object"}`` met het schema in de systeemprompt. Zo blijft één
adapter werken voor elke OpenAI-compatibele endpoint.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any, Final

import httpx

from kamerchat.llm.ports import ChatMessage

_MAX_POGINGEN: Final = 3
_PING_TIMEOUT: Final = 5.0
_MAX_FOUTLENGTE: Final = 300


class LlmApiError(RuntimeError):
    """De LLM-aanbieder gaf geen bruikbaar antwoord."""


class LlmHttpError(LlmApiError):
    """De aanbieder antwoordde met een HTTP-foutstatus."""

    def __init__(self, status_code: int, bericht: str) -> None:
        super().__init__(f"HTTP {status_code} van de LLM-aanbieder: {bericht}")
        self.status_code = status_code


class OpenAICompatibleLlm:
    """Chatcompletion-client voor elk endpoint dat de OpenAI-API nabootst."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        *,
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
        backoff_seconds: float = 0.5,
    ) -> None:
        """Onthoud endpoint en model; ``client`` mag een eigen (mock)client zijn."""
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._api_key = api_key
        self._timeout = timeout
        self._backoff_seconds = backoff_seconds
        self._eigen_client = client is None
        self._client = client if client is not None else httpx.AsyncClient(timeout=timeout)

    @property
    def model(self) -> str:
        """Modelnaam zoals de aanbieder hem kent."""
        return self._model

    async def aclose(self) -> None:
        """Sluit de eigen HTTP-client; een meegegeven client blijft van de aanroeper."""
        if self._eigen_client:
            await self._client.aclose()

    async def generate_json(
        self,
        messages: Sequence[ChatMessage],
        *,
        schema: dict[str, Any],
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> str:
        """Vraag JSON volgens ``schema`` en geef de ruwe content-string terug."""
        payload = self._payload(messages, temperature=temperature, max_tokens=max_tokens)
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "answer", "schema": schema, "strict": True},
        }
        try:
            return await self._chat(payload)
        except LlmHttpError as fout:
            if fout.status_code != 400 or not _wijst_op_json_schema(str(fout)):
                raise

        # Fallback: geen strict json_schema, dus het schema in de systeemprompt.
        fallback = self._payload(
            _met_schema_instructie(messages, schema),
            temperature=temperature,
            max_tokens=max_tokens,
        )
        fallback["response_format"] = {"type": "json_object"}
        return await self._chat(fallback)

    async def generate_text(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int = 800,
    ) -> str:
        """Vraag platte tekst, zonder ``response_format``."""
        payload = self._payload(messages, temperature=temperature, max_tokens=max_tokens)
        return await self._chat(payload)

    async def ping(self) -> bool:
        """Is ``/models`` bereikbaar? Geeft nooit een exception, alleen ``bool``."""
        try:
            antwoord = await self._client.get(
                self._url("models"),
                headers=self._headers(),
                timeout=min(self._timeout, _PING_TIMEOUT),
            )
        except Exception:
            # Een healthcheck mag nooit raisen, wat er ook misgaat.
            return False
        return antwoord.status_code < 400

    def _payload(
        self, messages: Sequence[ChatMessage], *, temperature: float, max_tokens: int
    ) -> dict[str, Any]:
        """De basis van elk request."""
        return {
            "model": self._model,
            "messages": [
                {"role": bericht.role, "content": bericht.content} for bericht in messages
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

    def _headers(self) -> dict[str, str]:
        """Headers, met Authorization als er een sleutel is."""
        headers = {"content-type": "application/json"}
        if self._api_key:
            headers["authorization"] = f"Bearer {self._api_key}"
        return headers

    def _url(self, pad: str) -> str:
        """Volledige URL van een endpoint onder ``base_url``."""
        return f"{self._base_url}/{pad.lstrip('/')}"

    async def _chat(self, payload: dict[str, Any]) -> str:
        """Doe één chatcompletion en haal de content uit het antwoord."""
        data = await self._post_json("chat/completions", payload)
        if not isinstance(data, dict):
            raise LlmApiError("Het antwoord van de LLM-aanbieder is geen JSON-object")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LlmApiError("Het antwoord van de LLM-aanbieder bevat geen choices")
        eerste = choices[0]
        if not isinstance(eerste, dict):
            raise LlmApiError("Het antwoord van de LLM-aanbieder heeft een onverwachte vorm")
        message = eerste.get("message")
        if not isinstance(message, dict):
            raise LlmApiError("Het antwoord van de LLM-aanbieder bevat geen message")
        content = message.get("content")
        if not isinstance(content, str) or not content:
            raise LlmApiError("Het antwoord van de LLM-aanbieder bevat geen tekstinhoud")
        return content

    async def _post_json(self, pad: str, payload: dict[str, Any]) -> Any:
        """POST met backoff op 429, 5xx en transportfouten; max drie pogingen."""
        laatste: Exception | None = None
        for poging in range(_MAX_POGINGEN):
            try:
                antwoord = await self._client.post(
                    self._url(pad),
                    json=payload,
                    headers=self._headers(),
                    timeout=self._timeout,
                )
            except httpx.TransportError as transportfout:
                laatste = transportfout
            else:
                if antwoord.status_code < 400:
                    try:
                        return antwoord.json()
                    except ValueError as fout:
                        raise LlmApiError(
                            "Het antwoord van de LLM-aanbieder is geen geldige JSON"
                        ) from fout
                http_fout = LlmHttpError(antwoord.status_code, _kort(antwoord.text))
                if antwoord.status_code != 429 and antwoord.status_code < 500:
                    raise http_fout
                laatste = http_fout
            if poging < _MAX_POGINGEN - 1:
                await asyncio.sleep(self._backoff_seconds * (2**poging))
        raise LlmApiError(
            f"De LLM-aanbieder gaf na {_MAX_POGINGEN} pogingen geen bruikbaar antwoord"
        ) from laatste


def _met_schema_instructie(
    messages: Sequence[ChatMessage], schema: dict[str, Any]
) -> list[ChatMessage]:
    """Zet het JSON-schema in de systeemprompt, voor de json_object-fallback."""
    instructie = (
        "Antwoord uitsluitend met één JSON-object dat aan dit JSON-schema voldoet:\n"
        f"{json.dumps(schema, ensure_ascii=False, indent=2)}"
    )
    berichten = list(messages)
    if berichten and berichten[0].role == "system":
        eerste = berichten[0]
        berichten[0] = ChatMessage(role="system", content=f"{eerste.content}\n\n{instructie}")
    else:
        berichten.insert(0, ChatMessage(role="system", content=instructie))
    return berichten


def _wijst_op_json_schema(tekst: str) -> bool:
    """Wijst deze foutmelding op een niet-ondersteunde ``response_format``?"""
    verlaagd = tekst.lower()
    return "json_schema" in verlaagd or "response_format" in verlaagd


def _kort(tekst: str) -> str:
    """Maak een foutmelding kort en leesbaar; nooit een halve megabyte log."""
    schoon = " ".join(tekst.split())
    if len(schoon) <= _MAX_FOUTLENGTE:
        return schoon
    return schoon[:_MAX_FOUTLENGTE] + "…"


__all__ = ["LlmApiError", "LlmHttpError", "OpenAICompatibleLlm"]
