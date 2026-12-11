"""Embedding-job: vult ``chunk.embedding`` voor rijen die nog leeg zijn."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kamerchat.db.schema import Chunk
from kamerchat.embeddings.ports import EmbeddingProvider


@dataclass(frozen=True, slots=True)
class EmbedStats:
    """Uitkomst van één embed-ronde."""

    geembed: int = 0
    resterend: int = 0
    dimensie: int = 0

    @property
    def klaar(self) -> bool:
        """Alles geembed?"""
        return self.resterend == 0


async def tel_ontbrekend(session_factory: async_sessionmaker[AsyncSession]) -> int:
    """Hoeveel chunks missen nog een vector?"""
    async with session_factory() as session:
        result = await session.execute(
            select(func.count()).select_from(Chunk).where(Chunk.embedding.is_(None))
        )
        return int(result.scalar_one())


async def embed_ontbrekend(
    session_factory: async_sessionmaker[AsyncSession],
    embedder: EmbeddingProvider,
    *,
    batch_size: int = 32,
    max_batches: int | None = None,
) -> EmbedStats:
    """Embed ontbrekende chunks in batches. Herstartbaar: lege rijen blijven leeg."""
    geembed = 0
    batches = 0
    while True:
        async with session_factory() as session:
            rijen = (
                await session.execute(
                    select(Chunk.id, Chunk.tekst)
                    .where(Chunk.embedding.is_(None))
                    .order_by(Chunk.id)
                    .limit(batch_size)
                )
            ).all()
            if not rijen:
                break
            ids: Sequence[UUID] = [rij[0] for rij in rijen]
            teksten: Sequence[str] = [rij[1] for rij in rijen]
            vectoren = await embedder.embed(teksten, kind="passage")
            await _bewaar(session, list(zip(ids, vectoren, strict=True)))
            await session.commit()
        geembed += len(rijen)
        batches += 1
        if max_batches is not None and batches >= max_batches:
            break
    return EmbedStats(
        geembed=geembed,
        resterend=await tel_ontbrekend(session_factory),
        dimensie=embedder.dimension,
    )


async def _bewaar(session: AsyncSession, paren: list[tuple[UUID, list[float]]]) -> None:
    """Schrijf vectoren weg in één ``update ... from (values ...)``-statement."""
    if not paren:
        return
    await session.execute(
        text(
            """
            update chunk
               set embedding = cast(:vector as vector)
             where id = :id
            """
        ),
        [{"id": chunk_id, "vector": _als_vector_literal(vector)} for chunk_id, vector in paren],
    )


def _als_vector_literal(vector: list[float]) -> str:
    """pgvector accepteert ``[0.1,0.2,...]`` als tekst-cast."""
    return "[" + ",".join(f"{value:.7f}" for value in vector) + "]"


__all__ = ["EmbedStats", "embed_ontbrekend", "tel_ontbrekend"]
