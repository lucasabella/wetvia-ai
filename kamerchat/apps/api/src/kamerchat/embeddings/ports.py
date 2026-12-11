"""Embedding-interface met expliciete query/passage-rollen."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, Protocol

EmbedKind = Literal["query", "passage"]


class EmbeddingProvider(Protocol):
    """Zet tekst om in vectoren van vaste lengte."""

    @property
    def model(self) -> str:
        """Model-id, gelijk aan ``embedding_config.model``."""
        ...

    @property
    def dimension(self) -> int:
        """Lengte van elke vector."""
        ...

    async def embed(self, texts: Sequence[str], *, kind: EmbedKind) -> list[list[float]]:
        """Embed in batch; volgorde blijft gelijk aan de input."""
        ...


__all__ = ["EmbedKind", "EmbeddingProvider"]
