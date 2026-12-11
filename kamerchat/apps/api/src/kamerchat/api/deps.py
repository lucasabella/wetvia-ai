"""Request-dependencies. Waarden komen uit ``app.state``, nooit uit de omgeving."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from fastapi import HTTPException, Request, status

from kamerchat.db.engine import DbStatus

if TYPE_CHECKING:
    from kamerchat.answer.pipeline import AnswerPipeline
    from kamerchat.retrieval.ports import Retriever


@dataclass(frozen=True, slots=True)
class HealthContext:
    """Alles wat de healthcheck nodig heeft, zonder I/O in de handler zelf."""

    version: str
    embedding_model: str
    embedding_dimension: int
    llm_model: str
    check_db: Callable[[], Awaitable[DbStatus]]


def get_health_context(request: Request) -> HealthContext:
    context: HealthContext = request.app.state.health_context
    return context


def get_retriever(request: Request) -> Retriever:
    retriever: Retriever | None = getattr(request.app.state, "retriever", None)
    if retriever is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Retrieval is niet geconfigureerd.",
        )
    return retriever


def get_answer_pipeline(request: Request) -> AnswerPipeline:
    pipeline: AnswerPipeline | None = getattr(request.app.state, "answer_pipeline", None)
    if pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="De answer-pipeline is niet geconfigureerd.",
        )
    return pipeline


__all__ = [
    "HealthContext",
    "get_answer_pipeline",
    "get_health_context",
    "get_retriever",
]
