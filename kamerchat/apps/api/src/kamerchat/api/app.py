"""FastAPI-app-factory. Leest zelf geen settings; ``bootstrap`` injecteert alles."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kamerchat.api.deps import HealthContext
from kamerchat.api.routes import (
    chat_router,
    feedback_router,
    health_router,
    search_router,
    sources_router,
    sprekers_router,
    stats_router,
)

if TYPE_CHECKING:
    from kamerchat.answer.pipeline import AnswerPipeline
    from kamerchat.api.routes.chat import QueryAnalyser
    from kamerchat.retrieval.ports import Retriever


def create_app(
    context: HealthContext,
    *,
    retriever: Retriever | None = None,
    answer_pipeline: AnswerPipeline | None = None,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    llm_model: str = "",
    query_analyser: QueryAnalyser | None = None,
    startup: Callable[[], Awaitable[None]] | None = None,
    shutdown: Callable[[], Awaitable[None]] | None = None,
    cors_origins: tuple[str, ...] = ("http://localhost:5173",),
) -> FastAPI:
    """Bouw de app met geinjecteerde dependencies."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if startup is not None:
            await startup()
        yield
        if shutdown is not None:
            await shutdown()

    app = FastAPI(
        title="Kamerchat",
        version=context.version,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cors_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.health_context = context
    app.state.retriever = retriever
    app.state.answer_pipeline = answer_pipeline
    app.state.llm_model = llm_model
    app.state.session_factory = session_factory
    app.state.query_analyser = query_analyser
    for router in (
        health_router,
        search_router,
        sources_router,
        sprekers_router,
        stats_router,
        chat_router,
        feedback_router,
    ):
        app.include_router(router)
    return app


__all__ = ["create_app"]
