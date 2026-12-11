"""``POST /api/feedback``: één duim per antwoord, niets meer."""

from __future__ import annotations

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kamerchat.api.schemas.chat import FeedbackIn
from kamerchat.db.schema import Feedback

router = APIRouter(prefix="/api", tags=["feedback"])


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    """Sessiefabriek uit ``app.state``; 503 als de app zonder database draait."""
    factory: async_sessionmaker[AsyncSession] | None = getattr(
        request.app.state, "session_factory", None
    )
    if factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Feedback opslaan kan niet zonder database.",
        )
    return factory


@router.post("/feedback", status_code=status.HTTP_204_NO_CONTENT)
async def feedback(
    body: FeedbackIn,
    factory: Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)],
) -> None:
    async with factory() as session:
        session.add(
            Feedback(
                id=uuid4(),
                vraag=body.vraag,
                antwoord=body.antwoord,
                chunk_ids=body.chunk_ids,
                score=body.score,
                opmerking=body.opmerking,
            )
        )
        await session.commit()


__all__ = ["router"]
