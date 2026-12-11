"""``GET /api/sprekers``: naamautocomplete voor het sprekerfilter."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from kamerchat.api.schemas.search import SprekerItem, SprekersResponse
from kamerchat.retrieval.adapters import SprekerZoeker

router = APIRouter(prefix="/api", tags=["sprekers"])


def get_spreker_zoeker(request: Request) -> SprekerZoeker:
    """Haal de retriever uit ``app.state`` en eis dat hij sprekers kan zoeken.

    De retriever komt uit ``app.state.retriever`` (net als bij ``get_retriever``);
    niet elke implementatie hoeft sprekers te kennen, dus een retriever zonder
    ``sprekers_suggestie`` levert een nette 503 en geen 500.
    """
    retriever: object | None = getattr(request.app.state, "retriever", None)
    if retriever is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Retrieval is niet geconfigureerd.",
        )
    if not isinstance(retriever, SprekerZoeker):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Sprekerzoek is niet geconfigureerd.",
        )
    return retriever


@router.get("/sprekers", response_model=SprekersResponse)
async def sprekers(
    zoeker: Annotated[SprekerZoeker, Depends(get_spreker_zoeker)],
    q: Annotated[str, Query(description="Naam of deel van een naam; niet leeg.")] = "",
    limit: Annotated[int, Query(ge=1, le=50, description="Aantal suggesties.")] = 10,
) -> SprekersResponse:
    """Zoek sprekers op naam, met hun fractie en het aantal chunks.

    Een lege ``q`` is een 422: zonder zoekterm is er niets te suggereren.
    """
    if not q.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="q mag niet leeg zijn.",
        )

    suggesties = await zoeker.sprekers_suggestie(q, limit)
    return SprekersResponse(
        sprekers=[SprekerItem.from_suggestie(suggestie) for suggestie in suggesties]
    )


__all__ = ["get_spreker_zoeker", "router"]
