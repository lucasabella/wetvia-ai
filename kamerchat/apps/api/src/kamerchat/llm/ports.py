"""LLM-interface. Elke adapter is OpenAI-compatibel of doet alsof."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Eén bericht in een chatcompletion."""

    role: Role
    content: str


class LlmProvider(Protocol):
    """Genereer JSON volgens schema, of platte tekst."""

    @property
    def model(self) -> str:
        """Modelnaam zoals de aanbieder hem kent."""
        ...

    async def generate_json(
        self,
        messages: Sequence[ChatMessage],
        *,
        schema: dict[str, Any],
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> str:
        """Return de ruwe JSON-string die aan ``schema`` voldoet."""
        ...

    async def generate_text(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int = 800,
    ) -> str:
        """Return platte tekst."""
        ...

    async def ping(self) -> bool:
        """Is het endpoint bereikbaar?"""
        ...


__all__ = ["ChatMessage", "LlmProvider", "Role"]
