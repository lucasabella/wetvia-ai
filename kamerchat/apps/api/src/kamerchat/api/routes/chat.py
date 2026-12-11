"""``POST /api/chat``: vraag, zoekplan, geverifieerd antwoord."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from kamerchat.answer.pipeline import AnswerPipeline
from kamerchat.answer.schema import VerifiedAnswer
from kamerchat.api.deps import get_answer_pipeline
from kamerchat.api.schemas.chat import ChatRequest, ChatResponse, ZoekplanUit
from kamerchat.llm.ports import ChatMessage
from kamerchat.query.analyse import Zoekplan, analyseer
from kamerchat.retrieval.ports import Filters

router = APIRouter(prefix="/api", tags=["chat"])

QueryAnalyser = Callable[[str], Awaitable[Zoekplan]]


def get_query_analyser(request: Request) -> QueryAnalyser:
    """De analyser uit ``app.state``, of de deterministische variant."""
    analyser: QueryAnalyser | None = getattr(request.app.state, "query_analyser", None)
    if analyser is not None:
        return analyser

    async def _deterministisch(vraag: str) -> Zoekplan:
        return await analyseer(vraag)

    return _deterministisch


def get_model_naam(request: Request) -> str:
    """Naam van het actieve model, alleen voor het antwoord-venster."""
    return str(getattr(request.app.state, "llm_model", ""))


def _samen(plan: Zoekplan, kort: Filters | None) -> Filters:
    """UI-filters winnen van wat de analyse afleidde."""
    basis = plan.filters
    if kort is None:
        return basis
    return Filters(
        van=kort.van or basis.van,
        tot=kort.tot or basis.tot,
        fractie=kort.fractie or basis.fractie,
        spreker=kort.spreker or basis.spreker,
        vergadering_soort=kort.vergadering_soort or basis.vergadering_soort,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    pipeline: Annotated[AnswerPipeline, Depends(get_answer_pipeline)],
    analyser: Annotated[QueryAnalyser, Depends(get_query_analyser)],
    model_naam: Annotated[str, Depends(get_model_naam)],
) -> ChatResponse:
    vraag = body.messages[-1].content
    geschiedenis = [
        ChatMessage(role=bericht.role, content=bericht.content) for bericht in body.messages[:-1]
    ]
    plan = await analyser(vraag)
    uit_ui = (
        Filters(
            van=body.filters.van,
            tot=body.filters.tot,
            fractie=body.filters.fractie,
            spreker=body.filters.spreker,
            vergadering_soort=body.filters.vergadering_soort,
        )
        if body.filters is not None
        else None
    )
    filters = _samen(plan, uit_ui)
    antwoord: VerifiedAnswer = await pipeline.answer(
        plan.zoektekst, filters=filters, geschiedenis=geschiedenis
    )
    return ChatResponse(
        **antwoord.model_dump(),
        zoekplan=ZoekplanUit(
            zoektekst=plan.zoektekst,
            fractie=filters.fractie,
            spreker=filters.spreker,
            van=filters.van,
            tot=filters.tot,
            uitleg=plan.uitleg,
        ),
        model=model_naam,
    )


__all__ = ["router"]
