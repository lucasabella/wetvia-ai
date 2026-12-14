"""Typed request and SSE event DTOs for the server-sent-events chat endpoint."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from wetvia.answer import DocumentRequest, DocumentReview, Guidance, GuidanceRequest, VerifiedAnswer
from wetvia.api.schemas.online import VoorstellenRequest
from wetvia.api.schemas.search import SourceMetadataResponse
from wetvia.retrieval import LocalResult, ServiceResult

type ChatMode = Literal["local", "cloud"]
type ChatRole = Literal["user", "assistant"]


class ChatMessageRequest(BaseModel):
    """A caller-provided user or assistant turn; callers cannot set system prompts."""

    model_config = ConfigDict(extra="forbid")

    role: ChatRole
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message content must not be blank")
        return value


class LocalRequest(BaseModel):
    """Zoek uitsluitend in de lokale CVDR-index. Gebruik gemeentenaam of GM-code."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    gemeente: str = Field(min_length=2, max_length=80)
    zoekterm: str = Field(min_length=2, max_length=200)
    peildatum: date
    aantal: int = Field(default=8, ge=1, le=25, strict=True)
    regeling: str | None = Field(default=None, pattern=r"^CVDR[0-9]{1,10}_[1-9][0-9]{0,5}$")


class ServiceRequest(BaseModel):
    """Zoek lokaal in de catalogus. Zonder gemeente alleen andere overheidsorganisaties."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    zoekterm: str = Field(min_length=2, max_length=200)
    peildatum: date
    gemeente: str | None = Field(default=None, min_length=2, max_length=80)
    organisatie: str | None = Field(default=None, min_length=2, max_length=200)
    doelgroep: Literal["particulier", "ondernemer"] | None = None
    aantal: int = Field(default=6, ge=1, le=25, strict=True)

    @model_validator(mode="after")
    def single_scope(self) -> "ServiceRequest":
        if self.gemeente and self.organisatie:
            raise ValueError("Kies een gemeente of een andere overheidsorganisatie.")
        return self


class ChatRequest(BaseModel):
    """One chat turn with bounded preceding conversation history."""

    model_config = ConfigDict(extra="forbid")

    messages: list[ChatMessageRequest] = Field(min_length=1, max_length=40)
    peildatum: date | None = None
    mode: ChatMode | None = None
    loketten: ServiceRequest | None = None
    stappenplan: GuidanceRequest | None = None
    documenten: DocumentRequest | None = None
    lokale_regels: LocalRequest | None = None
    kamer_overzicht: VoorstellenRequest | None = Field(
        default=None,
        description=(
            "Vraag expliciet een registratieoverzicht in plaats van modelanalyse. "
            "Alleen periode, soortfilter en paginering gaan naar de Tweede Kamer."
        ),
    )

    @model_validator(mode="after")
    def final_message_must_be_user(self) -> "ChatRequest":
        actions = (
            self.lokale_regels,
            self.kamer_overzicht,
            self.stappenplan,
            self.documenten,
            self.loketten,
        )
        if sum(action is not None for action in actions) > 1:
            raise ValueError("Kies één onderzoeksactie.")
        action = self.kamer_overzicht or self.lokale_regels or self.documenten or self.loketten
        if action and self.peildatum and action.peildatum != self.peildatum:
            raise ValueError("De peildatums moeten overeenkomen.")
        if self.messages[-1].role != "user":
            raise ValueError("the final chat message must be from the user")
        if len(self.messages[-1].content) > 2000:
            raise ValueError("the current user message must be at most 2000 characters")
        return self


class ChatSourceCard(BaseModel):
    """A source actually included in the prompt and assigned a visible label."""

    model_config = ConfigDict(extra="forbid")

    label: str
    chunk_id: UUID
    tekst: str
    metadata: SourceMetadataResponse
    score: float


class ChatSourcesEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["sources"]
    sources: list[ChatSourceCard]


class ChatAnswerEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["answer"]
    answer: VerifiedAnswer
    loketten: ServiceResult | None = Field(
        default_factory=lambda: None, exclude_if=lambda value: value is None
    )
    stappenplan: Guidance | None = Field(
        default_factory=lambda: None, exclude_if=lambda value: value is None
    )
    documenten: DocumentReview | None = Field(
        default_factory=lambda: None, exclude_if=lambda value: value is None
    )
    lokale_regels: LocalResult | None = Field(
        default_factory=lambda: None, exclude_if=lambda value: value is None
    )


class ChatErrorEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["error"]
    message: str = Field(min_length=1)


class ChatDoneEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["done"]


type ChatEvent = Annotated[
    ChatSourcesEvent | ChatAnswerEvent | ChatErrorEvent | ChatDoneEvent,
    Field(discriminator="type"),
]

__all__ = [
    "ChatAnswerEvent",
    "ChatDoneEvent",
    "ChatErrorEvent",
    "ChatEvent",
    "ChatMessageRequest",
    "ChatMode",
    "ChatRequest",
    "ChatRole",
    "ChatSourceCard",
    "ChatSourcesEvent",
    "LocalRequest",
    "ServiceRequest",
]
