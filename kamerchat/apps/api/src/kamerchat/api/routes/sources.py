"""``GET /api/sources/{chunk_id}``: één chunk met zijn broncontext."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from kamerchat.api.deps import get_retriever
from kamerchat.api.schemas.search import SourceResponse
from kamerchat.retrieval.ports import Retriever

router = APIRouter(prefix="/api", tags=["sources"])


@router.get("/sources/{chunk_id}", response_model=SourceResponse)
async def source(
    chunk_id: UUID,
    retriever: Annotated[Retriever, Depends(get_retriever)],
) -> SourceResponse:
    """Geef de volledige chunk met metadata, of 404 als die niet bestaat."""
    chunk = await retriever.get_source(chunk_id)
    if chunk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chunk niet gevonden.",
        )
    return SourceResponse.from_source_chunk(chunk)


__all__ = ["router"]
