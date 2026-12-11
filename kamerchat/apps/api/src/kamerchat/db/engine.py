"""Async engine en de gezondheidscheck op de database."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.ext.asyncio import create_async_engine as _create_async_engine


@dataclass(frozen=True, slots=True)
class DbStatus:
    """Resultaat van een gezondheidscheck."""

    ok: bool
    detail: str
    embedding_dimension: int | None = None
    active_model: str | None = None
    vector_column_dimension: int | None = None


def create_engine(url: str) -> AsyncEngine:
    """Maak een engine met een kleine pool; de API is leeslawaaierig maar niet groot."""
    return _create_async_engine(url, pool_size=5, max_overflow=5, pool_pre_ping=True)


async def _read_int(conn: object, sql: str) -> int | None:
    result = await conn.execute(text(sql))  # type: ignore[attr-defined]
    value = result.scalar_one_or_none()
    return int(value) if value is not None else None


async def check_database(engine: AsyncEngine) -> DbStatus:
    """Controleer verbinding, extensies en of de vectorbreedte bij de configuratie past."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("select 1"))
            active_model_row = await conn.execute(
                text(
                    "select model, dimensie from embedding_config "
                    "where actief order by model limit 1"
                )
            )
            active = active_model_row.first()
            column_dim = await _read_int(
                conn,
                """
                select att.atttypmod
                from pg_attribute att
                join pg_class cls on cls.oid = att.attrelid
                join pg_type typ on typ.oid = att.atttypid
                where cls.relname = 'chunk' and att.attname = 'embedding' and typ.typname = 'vector'
                """,
            )
    except Exception as exc:
        return DbStatus(ok=False, detail=f"database onbereikbaar: {type(exc).__name__}")

    if active is None:
        return DbStatus(
            ok=False,
            detail="geen actief embeddingmodel in embedding_config",
            vector_column_dimension=column_dim,
        )

    model, dimension = str(active[0]), int(active[1])
    if column_dim is not None and column_dim != dimension:
        return DbStatus(
            ok=False,
            detail=f"vectorbreedte {column_dim} past niet bij {model} ({dimension})",
            embedding_dimension=dimension,
            active_model=model,
            vector_column_dimension=column_dim,
        )
    return DbStatus(
        ok=True,
        detail="ok",
        embedding_dimension=dimension,
        active_model=model,
        vector_column_dimension=column_dim,
    )


async def dispose(engine: AsyncEngine) -> None:
    """Sluit de pool."""
    await engine.dispose()


__all__ = ["DbStatus", "check_database", "create_engine", "dispose"]
