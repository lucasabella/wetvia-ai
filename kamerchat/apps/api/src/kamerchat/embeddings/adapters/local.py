"""Lokale embeddings met sentence-transformers. Torch wordt pas bij gebruik geladen."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from kamerchat.embeddings.ports import EmbedKind

# E5-modellen willen een prefix; zonder die prefix verlies je recall.
_PREFIX = {"query": "query: ", "passage": "passage: "}


class LocalEmbedder:
    """Draait een SentenceTransformer op de CPU/GPU van de machine zelf."""

    def __init__(self, *, model: str, dimension: int, batch_size: int = 32) -> None:
        self._model_name = model
        self._dimension = dimension
        self._batch_size = max(1, batch_size)
        self._model: Any | None = None

    @property
    def model(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    def _load(self) -> Any:
        if self._model is None:
            try:
                from sentence_transformers import (  # type: ignore[import-not-found]
                    SentenceTransformer,
                )
            except ImportError as exc:  # pragma: no cover - alleen zonder extra
                raise RuntimeError(
                    "sentence-transformers is niet geinstalleerd; "
                    "installeer de extra 'embeddings' of kies EMBEDDING_PROVIDER=http"
                ) from exc
            self._model = SentenceTransformer(self._model_name, device="cpu")
        return self._model

    async def embed(self, texts: Sequence[str], *, kind: EmbedKind) -> list[list[float]]:
        """Embed synchroon (CPU-werk) en normaliseer de vectoren."""
        model = self._load()
        prepared = [f"{_PREFIX[kind]}{text}" for text in texts]
        vectors = model.encode(
            prepared,
            batch_size=self._batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        result = [[float(value) for value in vector] for vector in vectors]
        for vector in result:
            if len(vector) != self._dimension:
                raise RuntimeError(
                    f"model geeft {len(vector)} dimensies, EMBEDDING_DIMENSION={self._dimension}"
                )
        return result


__all__ = ["LocalEmbedder"]
