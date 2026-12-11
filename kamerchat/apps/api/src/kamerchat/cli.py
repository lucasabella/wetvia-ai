"""Command-line interface: ``kamerchat <commando>``."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

import typer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kamerchat import __version__
from kamerchat.config import Settings
from kamerchat.db.engine import check_database, create_engine, dispose
from kamerchat.db.session import session_factory
from kamerchat.embeddings.adapters.factory import build_embedder
from kamerchat.embeddings.ports import EmbeddingProvider
from kamerchat.ingest.embedding import embed_ontbrekend, tel_ontbrekend

app = typer.Typer(
    help="Kamerchat: chat over de verslagen van de Tweede Kamer.", no_args_is_help=True
)
db_app = typer.Typer(help="Database-onderhoud.", no_args_is_help=True)
ingest_app = typer.Typer(help="Verslagen inlezen.", no_args_is_help=True)
app.add_typer(db_app, name="db")
app.add_typer(ingest_app, name="ingest")


def _settings() -> Settings:
    return Settings()


def _embedder(settings: Settings, provider: str | None) -> EmbeddingProvider:
    gekozen = provider or settings.embedding_provider
    if gekozen not in ("local", "http", "fake"):
        raise typer.BadParameter("provider moet local, http of fake zijn")
    return build_embedder(
        provider=gekozen,  # type: ignore[arg-type]
        model=settings.embedding_model,
        dimension=settings.embedding_dimension,
        batch_size=settings.embedding_batch_size,
        base_url=settings.embedding_base_url,
        api_key=settings.embedding_api_key,
    )


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


@app.command()
def version() -> None:
    """Toon de versie."""
    typer.echo(__version__)


@app.command()
def health() -> None:
    """Controleer database, extensies en het embeddingcontract."""
    settings = _settings()

    async def _check() -> dict[str, object]:
        engine = create_engine(settings.database_url)
        try:
            status = await check_database(engine)
        finally:
            await dispose(engine)
        return {
            "ok": status.ok,
            "detail": status.detail,
            "actief_model": status.active_model,
            "config_dimensie": status.embedding_dimension,
            "kolom_dimensie": status.vector_column_dimension,
        }

    typer.echo(json.dumps(_run(_check()), indent=2, ensure_ascii=False))


@db_app.command("upgrade")
def db_upgrade(revisie: Annotated[str, typer.Argument()] = "head") -> None:
    """Draai de alembic-migraties (standaard tot ``head``)."""
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), revisie)
    typer.echo(f"gemigreerd tot {revisie}")


@ingest_app.command("sync")
def ingest_sync(
    vergaderjaar: Annotated[str | None, typer.Option(help="Bijv. 2025-2026")] = None,
    sinds: Annotated[str | None, typer.Option(help="Alleen wat na deze ISO-datum wijzigde")] = None,
    limit: Annotated[int | None, typer.Option(help="Stop na N verslagen")] = None,
    opnieuw: Annotated[bool, typer.Option(help="Ook al verwerkte verslagen opnieuw")] = False,
    embed: Annotated[bool, typer.Option(help="Direct embeddings maken")] = True,
    provider: Annotated[str | None, typer.Option(help="local|http|fake")] = None,
) -> None:
    """Haal de verslagenlijst op, dedupliceer per vergadering en verwerk ze."""
    from kamerchat.ingest.service import sync
    from kamerchat.tk.client import TkClient

    settings = _settings()
    gewijzigd = datetime.fromisoformat(sinds) if sinds else None

    async def _sync() -> dict[str, object]:
        engine = create_engine(settings.database_url)
        fabriek = session_factory(engine)
        embedder = _embedder(settings, provider) if embed else None
        try:
            async with TkClient(
                settings.tk_base_url,
                page_size=settings.tk_page_size,
                timeout=settings.tk_timeout_seconds,
            ) as client:
                stats = await sync(
                    fabriek,
                    client,
                    base_url=settings.tk_base_url,
                    embedder=embedder,
                    vergaderjaar=vergaderjaar,
                    gewijzigd_sinds=gewijzigd,
                    limit=limit,
                    opnieuw=opnieuw,
                )
        finally:
            await dispose(engine)
        return {
            "gezien": stats.verslagen_gezien,
            "verwerkt": stats.verslagen_verwerkt,
            "overgeslagen": stats.verslagen_overgeslagen,
            "chunks": stats.chunks,
            "sprekers": stats.sprekers,
            "fouten": stats.fouten,
        }

    typer.echo(json.dumps(_run(_sync()), indent=2, ensure_ascii=False))


@ingest_app.command("verslag")
def ingest_verslag(
    verslag_id: Annotated[str, typer.Option("--id", help="UUID van het Verslag")],
    embed: Annotated[bool, typer.Option(help="Direct embeddings maken")] = True,
    provider: Annotated[str | None, typer.Option(help="local|http|fake")] = None,
) -> None:
    """Lees één verslag in, bijvoorbeeld om de parser te testen."""
    from kamerchat.ingest.service import VerslagIngestor
    from kamerchat.tk.client import TkClient

    settings = _settings()

    async def _een() -> dict[str, object]:
        engine = create_engine(settings.database_url)
        fabriek = session_factory(engine)
        embedder = _embedder(settings, provider) if embed else None
        try:
            async with TkClient(
                settings.tk_base_url, timeout=settings.tk_timeout_seconds
            ) as client:
                meta = await client.get_verslag(UUID(verslag_id))
                if meta is None:
                    raise typer.BadParameter(f"verslag {verslag_id} bestaat niet")
                ingestor = VerslagIngestor(
                    fabriek, client, base_url=settings.tk_base_url, embedder=embedder
                )
                chunks, sprekers = await ingestor.ingest(meta)
        finally:
            await dispose(engine)
        return {"chunks": chunks, "sprekers": sprekers}

    typer.echo(json.dumps(_run(_een()), indent=2, ensure_ascii=False))


@app.command()
def embed(
    batch_size: Annotated[int, typer.Option(help="Chunks per batch")] = 32,
    max_batches: Annotated[int | None, typer.Option(help="Stop na N batches")] = None,
    provider: Annotated[str | None, typer.Option(help="local|http|fake")] = None,
) -> None:
    """Vul ``chunk.embedding`` voor rijen die nog leeg zijn."""
    settings = _settings()

    async def _embed() -> dict[str, object]:
        engine = create_engine(settings.database_url)
        fabriek = session_factory(engine)
        try:
            stats = await embed_ontbrekend(
                fabriek,
                _embedder(settings, provider),
                batch_size=batch_size,
                max_batches=max_batches,
            )
        finally:
            await dispose(engine)
        return {
            "geembed": stats.geembed,
            "resterend": stats.resterend,
            "dimensie": stats.dimensie,
        }

    typer.echo(json.dumps(_run(_embed()), indent=2, ensure_ascii=False))


@app.command()
def stats() -> None:
    """Toon hoe vol de index zit."""
    settings = _settings()

    async def _stats(fabriek: async_sessionmaker[AsyncSession]) -> dict[str, object]:
        async with fabriek() as session:
            een = (
                await session.execute(
                    text(
                        """
                        select
                            (select count(*) from vergadering) as vergaderingen,
                            (select count(*) from chunk) as chunks,
                            (select count(*) from chunk where embedding is not null) as geembed,
                            (select count(*) from spreker) as sprekers,
                            (select min(datum) from vergadering) as van,
                            (select max(datum) from vergadering) as tot
                        """
                    )
                )
            ).one()
        return {
            "vergaderingen": int(een[0]),
            "chunks": int(een[1]),
            "geembed": int(een[2]),
            "sprekers": int(een[3]),
            "van": str(een[4]) if een[4] else None,
            "tot": str(een[5]) if een[5] else None,
        }

    async def _run_stats() -> dict[str, object]:
        engine = create_engine(settings.database_url)
        fabriek = session_factory(engine)
        try:
            resultaat = await _stats(fabriek)
            resultaat["openstaand"] = await tel_ontbrekend(fabriek)
        finally:
            await dispose(engine)
        return resultaat

    typer.echo(json.dumps(_run(_run_stats()), indent=2, ensure_ascii=False))


def main() -> None:
    """Entrypoint van het ``kamerchat``-script."""
    app()


__all__ = ["app", "main"]
