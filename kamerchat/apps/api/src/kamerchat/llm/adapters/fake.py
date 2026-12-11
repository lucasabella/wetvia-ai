"""LLM-adapter voor tests: geeft terug wat je hebt klaargezet en doet niets zelf."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from kamerchat.llm.ports import ChatMessage

#: Soort aanroep dat op de fake is gedaan.
SoortOproep = Literal["json", "text"]


@dataclass(frozen=True, slots=True)
class LlmCall:
    """Eén geregistreerde aanroep, genoeg om de prompt in een test te controleren."""

    soort: SoortOproep
    messages: tuple[ChatMessage, ...]
    temperature: float
    max_tokens: int
    schema: dict[str, Any] | None = None


class FakeLlm:
    """LLM die niets genereert maar de klaargezette antwoorden teruggeeft.

    Handig voor tests van de answer-pipeline: je ziet precies welke prompt er
    werd gebouwd (``.calls``) en er gaat geen netwerk of model aan te pas.

    ``antwoorden`` mag één string zijn of een reeks. Bij een reeks krijgt de
    eerste ``generate_json``-aanroep het eerste antwoord, de tweede het tweede,
    enzovoort; is de reeks op, dan blijft het laatste antwoord gelden. Zonder
    geconfigureerd antwoord weigert de fake te antwoorden, zodat een test die
    *geen* LLM-call verwacht meteen omvalt als er toch een wordt gedaan.
    """

    def __init__(
        self,
        model: str = "fake",
        antwoorden: Sequence[str] | str = (),
        *,
        tekst: str = "",
        bereikbaar: bool = True,
    ) -> None:
        self._model = model
        self._antwoorden: list[str] = (
            [antwoorden] if isinstance(antwoorden, str) else list(antwoorden)
        )
        self._volgende = 0
        self.tekst = tekst
        self.bereikbaar = bereikbaar
        self.calls: list[LlmCall] = []

    @property
    def model(self) -> str:
        """Modelnaam; altijd dezelfde, het is een fake."""
        return self._model

    async def generate_json(
        self,
        messages: Sequence[ChatMessage],
        *,
        schema: dict[str, Any],
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> str:
        """Registreer de aanroep en geef het volgende klaargezette antwoord."""
        self.calls.append(
            LlmCall(
                soort="json",
                messages=tuple(messages),
                temperature=temperature,
                max_tokens=max_tokens,
                schema=schema,
            )
        )
        if not self._antwoorden:
            raise RuntimeError("FakeLlm heeft geen antwoord voor generate_json geconfigureerd")
        index = min(self._volgende, len(self._antwoorden) - 1)
        self._volgende += 1
        return self._antwoorden[index]

    async def generate_text(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int = 800,
    ) -> str:
        """Registreer de aanroep en geef de klaargezette tekst terug."""
        self.calls.append(
            LlmCall(
                soort="text",
                messages=tuple(messages),
                temperature=temperature,
                max_tokens=max_tokens,
            )
        )
        return self.tekst

    async def ping(self) -> bool:
        """Zeg of de fake 'bereikbaar' is; standaard wel."""
        return self.bereikbaar


__all__ = ["FakeLlm", "LlmCall", "SoortOproep"]
