"""Kies een embedder op basis van platte waarden, zonder settings te importeren."""

from __future__ import annotations

from typing import Literal

from kamerchat.embeddings.adapters.fake import FakeEmbedder
from kamerchat.embeddings.adapters.http import HttpEmbedder
from kamerchat.embeddings.adapters.local import LocalEmbedder
from kamerchat.embeddings.ports import EmbeddingProvider

Provider = Literal["local", "http", "fake"]


def build_embedder(
    *,
    provider: Provider,
    model: str,
    dimension: int,
    batch_size: int = 32,
    base_url: str = "",
    api_key: str = "",
) -> EmbeddingProvider:
    """Geef de embedder die bij ``provider`` hoort."""
    if provider == "fake":
        return FakeEmbedder(dimension=dimension)
    if provider == "http":
        return HttpEmbedder(
            base_url=base_url,
            model=model,
            dimension=dimension,
            api_key=api_key,
            batch_size=batch_size,
        )
    return LocalEmbedder(model=model, dimension=dimension, batch_size=batch_size)


__all__ = ["Provider", "build_embedder"]
