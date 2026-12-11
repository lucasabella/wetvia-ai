"""Contract van ``POST /api/chat`` en ``POST /api/feedback``."""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from kamerchat.answer.schema import VerifiedAnswer


class BerichtIn(BaseModel):
    """Eén bericht uit de gesprekshistorie."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def _niet_leeg(cls, waarde: str) -> str:
        schoon = waarde.strip()
        if not schoon:
            raise ValueError("content mag niet leeg zijn")
        return schoon


class FiltersIn(BaseModel):
    """Filters die de gebruiker expliciet in de UI zet."""

    model_config = ConfigDict(extra="forbid")

    van: date | None = None
    tot: date | None = None
    fractie: str | None = None
    spreker: str | None = None
    vergadering_soort: Literal["Plenair", "Commissie"] | None = None

    @model_validator(mode="after")
    def _periode_klopt(self) -> FiltersIn:
        if self.van and self.tot and self.van >= self.tot:
            raise ValueError("van moet voor tot liggen")
        return self


class ChatRequest(BaseModel):
    """De vraag plus optionele filters."""

    model_config = ConfigDict(extra="forbid")

    messages: list[BerichtIn] = Field(min_length=1)
    filters: FiltersIn | None = None

    @model_validator(mode="after")
    def _laatste_is_van_gebruiker(self) -> ChatRequest:
        if self.messages[-1].role != "user":
            raise ValueError("het laatste bericht moet van de gebruiker zijn")
        return self


class ZoekplanUit(BaseModel):
    """Welke filters de query-analyse heeft afgeleid; de UI toont ze."""

    model_config = ConfigDict(extra="forbid")

    zoektekst: str
    fractie: str | None = None
    spreker: str | None = None
    van: date | None = None
    tot: date | None = None
    uitleg: str = ""


class ChatResponse(VerifiedAnswer):
    """Het geverifieerde antwoord plus hoe de vraag is opgevat."""

    zoekplan: ZoekplanUit | None = None
    model: str = ""


class FeedbackIn(BaseModel):
    """Duim omhoog of omlaag bij een antwoord."""

    model_config = ConfigDict(extra="forbid")

    vraag: str = Field(min_length=1)
    antwoord: dict[str, object]
    chunk_ids: list[UUID] = Field(default_factory=list)
    score: Literal[-1, 1]
    opmerking: str | None = None


__all__ = [
    "BerichtIn",
    "ChatRequest",
    "ChatResponse",
    "FeedbackIn",
    "FiltersIn",
    "ZoekplanUit",
]
