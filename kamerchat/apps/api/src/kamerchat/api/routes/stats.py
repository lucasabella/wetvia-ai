"""``GET /api/stats``: tellingen over het corpus."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from kamerchat.api.schemas.search import StatsResponse
from kamerchat.retrieval.adapters import StatistiekBron

router = APIRouter(prefix="/api", tags=["stats"])


def get_statistiek_bron(request: Request) -> StatistiekBron:
    """Haal de retriever uit ``app.state`` en eis dat hij kan tellen.

    Zonder retriever of zonder ``statistieken()`` is dit een 503 en geen 500.
    """
    retriever: object | None = getattr(request.app.state, "retriever", None)
    if retriever is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Retrieval is niet geconfigureerd.",
        )
    if not isinstance(retriever, StatistiekBron):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Statistieken zijn niet geconfigureerd.",
        )
    return retriever


@router.get("/stats", response_model=StatsResponse)
async def stats(bron: Annotated[StatistiekBron, Depends(get_statistiek_bron)]) -> StatsResponse:
    """Tel vergaderingen, chunks en sprekers, met de periode en het aantal vectoren."""
    return StatsResponse.from_statistieken(await bron.statistieken())


__all__ = ["get_statistiek_bron", "router"]
