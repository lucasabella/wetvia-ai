"""Date-scoped, extractive chat endpoint."""

import asyncio
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from wetvia.answer import Selection, answer
from wetvia.api.deps import get_retriever
from wetvia.api.routes.search import scored_response
from wetvia.api.schemas.search import ScoredChunkResponse
from wetvia.llm import LLMProvider
from wetvia.retrieval import Retriever

router = APIRouter(prefix="/api", tags=["chat"])


class Question(BaseModel):
    vraag: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    peildatum: date


class AnswerV1(BaseModel):
    status: Literal["gevonden", "onzeker"]
    peildatum: date
    selections: list[Selection]
    sources: list[ScoredChunkResponse]
    retrieval_ms: int
    generation_ms: int | None
    rejected: int
    model: str
    threshold: float


@router.post("/chat")
async def chat(
    body: Question, request: Request, retriever: Annotated[Retriever, Depends(get_retriever)]
) -> AnswerV1:
    provider: LLMProvider | None = getattr(request.app.state, "llm", None)
    if provider is None:
        raise HTTPException(503, "Geen taalmodel ingesteld.")
    threshold: float = request.app.state.threshold
    try:
        async with asyncio.timeout(60):
            result = await answer(body.vraag, body.peildatum, retriever, provider, threshold)
    except TimeoutError as exc:
        raise HTTPException(504, "De zoektijd is verstreken.") from exc
    except Exception as exc:
        # Provider errors can contain private query text or connection details.
        raise HTTPException(503, "Zoeken is tijdelijk niet beschikbaar.") from exc
    return AnswerV1(
        status="gevonden" if result.selections else "onzeker",
        peildatum=body.peildatum,
        selections=result.selections,
        sources=[scored_response(hit) for hit in result.hits],
        retrieval_ms=result.retrieval_ms,
        generation_ms=result.generation_ms,
        rejected=result.rejected,
        model=request.app.state.model,
        threshold=threshold,
    )
