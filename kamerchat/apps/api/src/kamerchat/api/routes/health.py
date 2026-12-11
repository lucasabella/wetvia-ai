"""``GET /api/health``: database, embeddings en LLM in één antwoord."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from kamerchat.api.deps import HealthContext, get_health_context
from kamerchat.api.schemas.health import HealthComponent, HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(context: Annotated[HealthContext, Depends(get_health_context)]) -> HealthResponse:
    db_status = await context.check_db()
    database = HealthComponent(ok=db_status.ok, detail=db_status.detail)
    embeddings = HealthComponent(
        ok=db_status.ok and db_status.embedding_dimension == context.embedding_dimension,
        detail=(
            f"{context.embedding_model} ({context.embedding_dimension}d)"
            if db_status.ok
            else (db_status.active_model or "onbekend")
        ),
    )
    llm = HealthComponent(
        ok=bool(context.llm_model),
        detail=context.llm_model or "geen LLM_MODEL geconfigureerd",
    )
    alles_ok = database.ok and embeddings.ok and llm.ok
    return HealthResponse(
        status="ok" if alles_ok else "degraded",
        version=context.version,
        database=database,
        embeddings=embeddings,
        llm=llm,
    )


__all__ = ["router"]
