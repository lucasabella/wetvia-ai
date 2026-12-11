"""``GET /api/search``: hybride zoeken voor het bronnenpaneel en voor debug."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from kamerchat.api.deps import get_retriever
from kamerchat.api.schemas.search import SearchResponse, SearchResult
from kamerchat.retrieval.ports import Filters, Retriever

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search", response_model=SearchResponse)
async def search(
    retriever: Annotated[Retriever, Depends(get_retriever)],
    q: Annotated[str, Query(description="Zoekvraag; mag niet leeg zijn.")] = "",
    van: Annotated[date | None, Query(description="Vroegste dag (incl.).")] = None,
    tot: Annotated[date | None, Query(description="Laatste dag (incl.).")] = None,
    fractie: Annotated[str | None, Query(description="Exacte fractienaam.")] = None,
    spreker: Annotated[str | None, Query(description="Naam of deel van een naam.")] = None,
    k: Annotated[int, Query(ge=1, le=50, description="Aantal treffers.")] = 10,
) -> SearchResponse:
    """Zoek chunks met full-text én vector, gefuseerd met RRF.

    Een lege ``q`` is een 422; een ontbrekende retriever een 503 (die fout komt
    uit ``get_retriever``). De filters zijn hard: wat er niet in past, valt af.
    """
    if not q.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="q mag niet leeg zijn.",
        )

    filters = Filters(van=van, tot=tot, fractie=fractie, spreker=spreker)
    treffers = await retriever.search(q, k=k, filters=filters)
    return SearchResponse(results=[SearchResult.from_scored_chunk(treffer) for treffer in treffers])


__all__ = ["router"]
