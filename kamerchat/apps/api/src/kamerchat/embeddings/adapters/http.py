"""Embeddings via een OpenAI-compatibel endpoint (bijv. Scaleway of Mistral)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import httpx

from kamerchat.embeddings.ports import EmbedKind


class HttpEmbedder:
    """Praat met ``POST {base_url}/embeddings``; batches blijven binnen de limiet."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        dimension: int,
        api_key: str = "",
        batch_size: int = 32,
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not base_url:
            raise ValueError("base_url is verplicht voor de HTTP-embedder")
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._dimension = dimension
        self._api_key = api_key
        self._batch_size = max(1, batch_size)
        self._timeout = timeout
        self._client = client

    @property
    def model(self) -> str:
        return self._model

    @property
    def dimension(self) -> int:
        return self._dimension

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    async def embed(self, texts: Sequence[str], *, kind: EmbedKind) -> list[list[float]]:
        """Embed in batches en controleer de dimensie van elk antwoord."""
        vectors: list[list[float]] = []
        async with self._client_or_new() as client:
            for start in range(0, len(texts), self._batch_size):
                batch = list(texts[start : start + self._batch_size])
                response = await client.post(
                    f"{self._base_url}/embeddings",
                    headers=self._headers(),
                    json={"model": self._model, "input": batch, "input_type": kind},
                )
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
                for item in payload.get("data", []):
                    vector = [float(value) for value in item["embedding"]]
                    if len(vector) != self._dimension:
                        raise RuntimeError(
                            f"embeddingdimensie {len(vector)} past niet bij "
                            f"EMBEDDING_DIMENSION={self._dimension}"
                        )
                    vectors.append(vector)
        if len(vectors) != len(texts):
            raise RuntimeError(f"verwachtte {len(texts)} vectoren, kreeg {len(vectors)}")
        return vectors

    def _client_or_new(self) -> _ClientContext:
        return _ClientContext(self._client, self._timeout, self._headers())


class _ClientContext:
    """Gebruik een meegegeven client, of maak er tijdelijk een."""

    def __init__(
        self, client: httpx.AsyncClient | None, timeout: float, headers: dict[str, str]
    ) -> None:
        self._client = client
        self._timeout = timeout
        self._headers = headers
        self._owned: httpx.AsyncClient | None = None

    async def __aenter__(self) -> httpx.AsyncClient:
        if self._client is not None:
            return self._client
        self._owned = httpx.AsyncClient(timeout=self._timeout, headers=self._headers)
        return self._owned

    async def __aexit__(self, *_: object) -> None:
        if self._owned is not None:
            await self._owned.aclose()


__all__ = ["HttpEmbedder"]
