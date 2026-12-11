"""Het antwoordcontract: wat het model mag teruggeven en wat de server afdwingt.

``AnswerV1`` is wat het model moet produceren; ``VerifiedAnswer`` is hetzelfde
antwoord nadat de pipeline de citaten heeft gecontroleerd en de gebruikte bronnen
eraan heeft gehangen. ``extra='forbid'`` staat op beide: een veld dat hier niet
is afgesproken, is een fout en geen uitbreiding.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from kamerchat.retrieval.ports import SourceChunk

#: ``beantwoord`` betekent: er zijn punten en elk punt rust op een echte bron.
AnswerStatus = Literal["beantwoord", "onzeker", "buiten_scope"]

#: Harde bovengrens voor de samenvatting, in woorden.
MAX_SAMENVATTING_WOORDEN = 60

# Woorden die OpenAI's ``response_format`` niet als zodanig kent, of die het
# model alleen maar op het verkeerde been zetten (een default die het overneemt).
# De echte controle gebeurt altijd nog met pydantic, hier alleen de vorm.
_NIET_IN_HET_SCHEMA = frozenset(
    {"title", "format", "default", "minLength", "maxLength", "minItems", "maxItems", "pattern"}
)


class _AntwoordModel(BaseModel):
    """Basis: geen extra velden, geen toevalligheden."""

    model_config = ConfigDict(extra="forbid")


class AnswerPoint(_AntwoordModel):
    """Eén bewering met de bronnen waarop hij rust."""

    tekst: Annotated[str, Field(min_length=1)]
    bron_ids: Annotated[list[UUID], Field(min_length=1)]

    @field_validator("tekst")
    @classmethod
    def _tekst_niet_leeg(cls, waarde: str) -> str:
        schoon = waarde.strip()
        if not schoon:
            raise ValueError("tekst mag niet leeg zijn")
        return schoon

    @field_validator("bron_ids")
    @classmethod
    def _bron_ids_uniek(cls, waarde: list[UUID]) -> list[UUID]:
        # Dubbele id's zijn geen leugen, alleen ruis: samenvoegen is eerlijker
        # dan het hele antwoord laten struikelen. De volgorde blijft behouden.
        return list(dict.fromkeys(waarde))


class Citation(_AntwoordModel):
    """Een letterlijke passage uit één bron."""

    bron_id: UUID
    quote: Annotated[str, Field(min_length=1)]

    @field_validator("quote")
    @classmethod
    def _quote_niet_leeg(cls, waarde: str) -> str:
        schoon = waarde.strip()
        if not schoon:
            raise ValueError("quote mag niet leeg zijn")
        return schoon


class AnswerV1(_AntwoordModel):
    """Het antwoordcontract van versie 1."""

    status: AnswerStatus
    samenvatting: Annotated[str, Field(min_length=1)]
    punten: list[AnswerPoint] = Field(default_factory=list)
    citaten: list[Citation] = Field(default_factory=list)
    voorbehouden: list[str] = Field(default_factory=list)
    vervolgvragen: list[str] = Field(default_factory=list)

    @field_validator("samenvatting")
    @classmethod
    def _samenvatting_binnen_de_grens(cls, waarde: str) -> str:
        schoon = " ".join(waarde.split())
        if not schoon:
            raise ValueError("samenvatting mag niet leeg zijn")
        aantal = len(schoon.split(" "))
        if aantal > MAX_SAMENVATTING_WOORDEN:
            raise ValueError(
                f"samenvatting mag hoogstens {MAX_SAMENVATTING_WOORDEN} woorden bevatten, "
                f"niet {aantal}"
            )
        return schoon

    @model_validator(mode="after")
    def _beantwoord_vereist_punten(self) -> Self:
        if self.status == "beantwoord" and not self.punten:
            raise ValueError("status 'beantwoord' vereist minstens één punt")
        return self


class VerifiedAnswer(AnswerV1):
    """Een antwoord waarvan de citaten zijn gecontroleerd en de bronnen bekend zijn."""

    bronnen: list[SourceChunk] = Field(default_factory=list)
    verifier_notes: list[str] = Field(default_factory=list)


def answer_v1_json_schema() -> dict[str, Any]:
    """JSON-schema van :class:`AnswerV1` voor ``response_format``.

    OpenAI's strict-mode eist dat *elk* veld in ``required`` staat en dat elk
    object ``additionalProperties: false`` heeft; pydantic laat velden met een
    default weg uit ``required``. Deze functie trekt dat recht en haalt
    sleutelwoorden weg die aanbieders niet ondersteunen. De inhoudelijke
    controle blijft daarna gewoon bij pydantic.
    """
    schema = AnswerV1.model_json_schema()
    _maak_streng(schema)
    return schema


def _maak_streng(schema: dict[str, Any]) -> None:
    """Werk één (deel)schema ter plekke bij naar de strict-vorm."""
    for sleutel in list(schema):
        if sleutel in _NIET_IN_HET_SCHEMA:
            del schema[sleutel]
    eigenschappen = schema.get("properties")
    if isinstance(eigenschappen, dict):
        schema["required"] = list(eigenschappen)
        schema["additionalProperties"] = False
        for subschema in eigenschappen.values():
            if isinstance(subschema, dict):
                _maak_streng(subschema)
    items = schema.get("items")
    if isinstance(items, dict):
        _maak_streng(items)
    definities = schema.get("$defs")
    if isinstance(definities, dict):
        for subschema in definities.values():
            if isinstance(subschema, dict):
                _maak_streng(subschema)


__all__ = [
    "MAX_SAMENVATTING_WOORDEN",
    "AnswerPoint",
    "AnswerStatus",
    "AnswerV1",
    "Citation",
    "VerifiedAnswer",
    "answer_v1_json_schema",
]
