"""Request dependencies. Values come from ``app.state``, never from the environment."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass

from fastapi import HTTPException, Request, status

from nl_wetten_ingest import KamerClient
from wetvia.answer import AnswerPipeline
from wetvia.api.schemas.chat import ChatMode
from wetvia.db.engine import DbStatus
from wetvia.retrieval import LocalArchive, Retriever, ServiceArchive


@dataclass(frozen=True, slots=True)
class HealthContext:
    version: str
    check_db: Callable[[], Awaitable[DbStatus]]
    local_configured: bool = True
    cloud_configured: bool = False
    cloud_processor: str | None = None


@dataclass(frozen=True, slots=True)
class ChatContext:
    answer_pipelines: Mapping[ChatMode, AnswerPipeline]
    kamer: KamerClient | None = None
    local_archive: LocalArchive | None = None
    retriever: Retriever | None = None
    service_archive: ServiceArchive | None = None


def get_health_context(request: Request) -> HealthContext:
    context: HealthContext = request.app.state.health_context
    return context


def get_retriever(request: Request) -> Retriever:
    retriever: Retriever | None = getattr(request.app.state, "retriever", None)
    if retriever is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Retrieval is not configured.",
        )
    return retriever


def get_chat_context(request: Request) -> ChatContext:
    answer_pipelines: object = getattr(request.app.state, "answer_pipelines", None)
    if not isinstance(answer_pipelines, Mapping):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat is not configured.",
        )
    return ChatContext(
        answer_pipelines,
        request.app.state.kamer,
        request.app.state.local_archive,
        request.app.state.retriever,
        request.app.state.service_archive,
    )
