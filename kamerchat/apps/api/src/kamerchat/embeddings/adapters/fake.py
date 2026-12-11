"""Deterministische embedder voor tests en voor ontwikkelen zonder model."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence

from kamerchat.embeddings.ports import EmbedKind

_WOORD = re.compile(r"[\w-]+", re.UNICODE)


class FakeEmbedder:
    """Hasht woorden naar vaste dimensies: gelijke tekst geeft gelijke vectoren.

    Niet semantisch, maar wel bruikbaar om de pijplijn end-to-end te draaien
    zonder model van 2 GB te downloaden.
    """

    def __init__(self, *, dimension: int = 1024, model: str = "fake-embedder") -> None:
        if dimension <= 0:
            raise ValueError("dimension moet positief zijn")
        self._dimension = dimension
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    @property
    def dimension(self) -> int:
        return self._dimension

    async def embed(self, texts: Sequence[str], *, kind: EmbedKind) -> list[list[float]]:
        """Embed met woordhashing; ``kind`` verandert alleen de seed licht."""
        prefix = "q" if kind == "query" else "p"
        return [self._vector(f"{prefix}:{text}") for text in texts]

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        for token in _WOORD.findall(text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self._dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            vector[0] = 1.0
            return vector
        return [value / norm for value in vector]


__all__ = ["FakeEmbedder"]
