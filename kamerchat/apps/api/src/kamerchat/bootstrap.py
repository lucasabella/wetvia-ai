"""Enige plek die settings leest en adapters kiest."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from kamerchat import __version__
from kamerchat.answer.pipeline import AnswerPipeline
from kamerchat.api.app import create_app
from kamerchat.api.deps import HealthContext
from kamerchat.config import Settings
from kamerchat.db.engine import check_database, create_engine, dispose
from kamerchat.db.session import session_factory
from kamerchat.embeddings.adapters.factory import build_embedder
from kamerchat.llm.adapters.openai_compat import OpenAICompatibleLlm
from kamerchat.query.analyse import Zoekplan, analyseer
from kamerchat.retrieval.adapters.pg import PgRetriever


async def ensure_embedding_config(engine: AsyncEngine, *, model: str, dimensie: int) -> None:
    """Zet ``model`` actief in ``embedding_config`` en deactiveer de rest.

    Idempotent. De healthcheck vergelijkt deze dimensie met de fysieke
    vectorbreedte, zodat een half uitgevoerde modelwissel meteen opvalt.
    """
    async with engine.begin() as conn:
        await conn.execute(
            text(
                """
                insert into embedding_config (model, dimensie, genormaliseerd, actief)
                values (:model, :dimensie, true, true)
                on conflict (model) do update
                    set dimensie = excluded.dimensie, actief = true
                """
            ),
            {"model": model, "dimensie": dimensie},
        )
        await conn.execute(
            text("update embedding_config set actief = false where model <> :model"),
            {"model": model},
        )


def _maak_analyser(
    llm: OpenAICompatibleLlm, retriever: PgRetriever
) -> Callable[[str], Awaitable[Zoekplan]]:
    """Query-analyse met naamresolutie tegen de sprekerstabel."""

    async def _resolve(naam: str) -> str | None:
        suggesties = await retriever.sprekers_suggestie(naam, limit=5)
        if not suggesties:
            return None
        # Alleen een harde filter als de match overtuigend is: één naam die de
        # gezochte achternaam bevat. Anders liever geen filter dan een verkeerde.
        for suggestie in suggesties:
            if naam.lower().split()[-1] in suggestie.naam.lower():
                return suggestie.naam
        return None

    async def _analyseer(vraag: str) -> Zoekplan:
        return await analyseer(vraag, llm=llm, resolve_spreker=_resolve)

    return _analyseer


def build_app(settings: Settings | None = None) -> FastAPI:
    """Bouw de app voor uvicorn: ``uvicorn kamerchat.bootstrap:build_app --factory``."""
    resolved = settings or Settings()
    engine = create_engine(resolved.database_url)
    fabriek: async_sessionmaker[AsyncSession] = session_factory(engine)
    embedder = build_embedder(
        provider=resolved.embedding_provider,
        model=resolved.embedding_model,
        dimension=resolved.embedding_dimension,
        batch_size=resolved.embedding_batch_size,
        base_url=resolved.embedding_base_url,
        api_key=resolved.embedding_api_key,
    )
    retriever = PgRetriever(fabriek, embedder)

    llm: OpenAICompatibleLlm | None = None
    pipeline: AnswerPipeline | None = None
    analyser: Callable[[str], Awaitable[Zoekplan]] | None = None
    if resolved.llm_model:
        llm = OpenAICompatibleLlm(
            resolved.llm_base_url,
            resolved.llm_model,
            resolved.llm_api_key,
            timeout=resolved.llm_timeout_seconds,
        )
        pipeline = AnswerPipeline(
            retriever,
            llm,
            max_sources=resolved.answer_max_sources,
            abstention_tau=resolved.answer_abstention_tau,
            max_source_tokens=resolved.answer_max_source_tokens,
            temperature=resolved.answer_temperature,
            max_tokens=resolved.answer_max_tokens,
        )
        analyser = _maak_analyser(llm, retriever)

    async def startup() -> None:
        await ensure_embedding_config(
            engine, model=resolved.embedding_model, dimensie=resolved.embedding_dimension
        )

    @asynccontextmanager
    async def _noop() -> AsyncIterator[None]:
        yield

    context = HealthContext(
        version=__version__,
        embedding_model=resolved.embedding_model,
        embedding_dimension=resolved.embedding_dimension,
        llm_model=resolved.llm_model,
        check_db=lambda: check_database(engine),
    )

    async def shutdown() -> None:
        await dispose(engine)

    return create_app(
        context,
        retriever=retriever,
        answer_pipeline=pipeline,
        session_factory=fabriek,
        llm_model=resolved.llm_model,
        query_analyser=analyser,
        startup=startup,
        shutdown=shutdown,
    )


__all__ = ["build_app", "ensure_embedding_config"]
