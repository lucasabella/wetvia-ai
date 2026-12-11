"""Ingest: van OData-metadata naar rijen in ``vergadering`` en ``chunk``."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kamerchat.db.schema import Chunk, Spreker, SprekerFractie, Vergadering
from kamerchat.ingest.chunk import ChunkDraft, chunk_verslag
from kamerchat.ingest.parse import ParsedVerslag, parse_verslag
from kamerchat.text import normaliseer_zoek
from kamerchat.tk.models import VerslagMeta, kies_publicatie

if TYPE_CHECKING:
    from kamerchat.embeddings.ports import EmbeddingProvider
    from kamerchat.tk.client import TkClient


@dataclass(frozen=True, slots=True)
class IngestStats:
    """Uitkomst van een sync of een losse ingest."""

    verslagen_gezien: int = 0
    verslagen_verwerkt: int = 0
    verslagen_overgeslagen: int = 0
    chunks: int = 0
    sprekers: int = 0
    fouten: int = 0

    def plus(self, **delta: int) -> IngestStats:
        """Tel velden op en geef een nieuwe stats terug."""
        return IngestStats(
            verslagen_gezien=self.verslagen_gezien + delta.get("verslagen_gezien", 0),
            verslagen_verwerkt=self.verslagen_verwerkt + delta.get("verslagen_verwerkt", 0),
            verslagen_overgeslagen=self.verslagen_overgeslagen
            + delta.get("verslagen_overgeslagen", 0),
            chunks=self.chunks + delta.get("chunks", 0),
            sprekers=self.sprekers + delta.get("sprekers", 0),
            fouten=self.fouten + delta.get("fouten", 0),
        )


def bron_url(base_url: str, verslag_id: UUID) -> str:
    """Mensleesbare bron-URL van het verslag (het ``/resource``-bestand)."""
    return f"{base_url}/Verslag({verslag_id})/resource"


class VerslagIngestor:
    """Schrijft één verslag weg: vergadering, chunks, sprekers."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        client: TkClient,
        *,
        base_url: str,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._client = client
        self._base_url = base_url
        self._embedder = embedder

    async def ingest(self, meta: VerslagMeta) -> tuple[int, int]:
        """Verwerk één verslag. Retourneert (aantal chunks, aantal sprekers)."""
        if meta.datum is None:
            raise ValueError(f"verslag {meta.id} heeft geen vergaderdatum")
        xml = await self._client.download_verslag(meta.id)
        parsed = parse_verslag(xml)
        drafts = chunk_verslag(parsed)
        if not drafts:
            raise ValueError(f"verslag {meta.id} bevat geen spreekbeurten")

        embeddings: list[list[float] | None] = [None] * len(drafts)
        if self._embedder is not None:
            vectors = await self._embedder.embed([draft.tekst for draft in drafts], kind="passage")
            embeddings = list(vectors)

        async with self._session_factory() as session:
            await _upsert_vergadering(session, meta, parsed, self._base_url)
            await session.execute(delete(Chunk).where(Chunk.vergadering_id == meta.vergadering_id))
            for index, (draft, vector) in enumerate(zip(drafts, embeddings, strict=True)):
                session.add(_chunk_row(meta, draft, vector, index))
            sprekers = await _upsert_sprekers(session, drafts, parsed.datum)
            await session.commit()

        return len(drafts), sprekers


def _chunk_row(
    meta: VerslagMeta, draft: ChunkDraft, vector: list[float] | None, index: int
) -> Chunk:
    zoek = (
        normaliseer_zoek(
            " ".join(part for part in (draft.spreker_naam, draft.spreker_fractie) if part)
        )
        if draft.spreker_naam
        else None
    )
    return Chunk(
        id=uuid4(),
        vergadering_id=meta.vergadering_id,
        chunk_index=index,
        soort=draft.soort,
        tekst=draft.tekst,
        activiteit_soort=draft.activiteit_soort,
        agendapunt_titel=draft.agendapunt_titel,
        agendapunt_onderwerp=draft.agendapunt_onderwerp,
        parlisid=draft.parlisid,
        spreker_id=draft.spreker_id,
        spreker_naam=draft.spreker_naam,
        spreker_fractie=draft.spreker_fractie,
        spreker_functie=draft.spreker_functie,
        is_voorzitter=draft.is_voorzitter,
        spreker_zoek=zoek,
        tijd_begin=draft.tijd_begin,
        tijd_eind=draft.tijd_eind,
        embedding=vector,
    )


async def _upsert_vergadering(
    session: AsyncSession, meta: VerslagMeta, parsed: ParsedVerslag, base_url: str
) -> None:
    waarden = {
        "id": meta.id,
        "vergadering_id": meta.vergadering_id,
        "titel": parsed.titel,
        "soort": parsed.soort,
        "datum": parsed.datum,
        "vergaderjaar": parsed.vergaderjaar or meta.vergaderjaar,
        "zaal": parsed.zaal,
        "publicatiestatus": meta.publicatiestatus,
        "bron_url": bron_url(base_url, meta.id),
        "api_gewijzigd_op": meta.api_gewijzigd_op,
    }
    stmt = pg_insert(Vergadering).values(**waarden)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Vergadering.vergadering_id],
        set_={
            "id": stmt.excluded.id,
            "titel": stmt.excluded.titel,
            "soort": stmt.excluded.soort,
            "datum": stmt.excluded.datum,
            "vergaderjaar": stmt.excluded.vergaderjaar,
            "zaal": stmt.excluded.zaal,
            "publicatiestatus": stmt.excluded.publicatiestatus,
            "bron_url": stmt.excluded.bron_url,
            "api_gewijzigd_op": stmt.excluded.api_gewijzigd_op,
            "verwerkt_op": text("now()"),
        },
    )
    await session.execute(stmt)


async def _upsert_sprekers(
    session: AsyncSession, drafts: tuple[ChunkDraft, ...], datum: date
) -> int:
    """Registreer sprekers en hun fractie; alleen Kamerleden hebben een id."""
    gezien: dict[UUID, tuple[str, str | None, str | None, str | None]] = {}
    for draft in drafts:
        if draft.spreker_id is None:
            continue
        naam_van_spreker = draft.spreker_naam
        if not naam_van_spreker:
            continue
        if draft.spreker_id not in gezien:
            voornaam, _, achternaam = naam_van_spreker.partition(" ")
            gezien[draft.spreker_id] = (
                naam_van_spreker,
                voornaam or None,
                achternaam or None,
                draft.spreker_fractie,
            )
    if not gezien:
        return 0

    stempel = datetime.combine(datum, datetime.min.time(), tzinfo=UTC)
    for spreker_id, (naam, spreker_voornaam, spreker_achternaam, fractie) in gezien.items():
        stmt = pg_insert(Spreker).values(
            id=spreker_id,
            weergavenaam=naam,
            voornaam=spreker_voornaam,
            achternaam=spreker_achternaam,
            zoeknaam=normaliseer_zoek(naam),
            eerste_keer=stempel,
            laatste_keer=stempel,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[Spreker.id],
            set_={"weergavenaam": stmt.excluded.weergavenaam},
        )
        await session.execute(stmt)
        if fractie:
            fractie_stmt = pg_insert(SprekerFractie).values(
                spreker_id=spreker_id, fractie=fractie, van=stempel
            )
            await session.execute(
                fractie_stmt.on_conflict_do_nothing(
                    index_elements=[
                        SprekerFractie.spreker_id,
                        SprekerFractie.fractie,
                        SprekerFractie.van,
                    ]
                )
            )

    ids = list(gezien)
    await session.execute(
        text(
            """
            update spreker s
               set eerste_keer = least(s.eerste_keer, :stempel),
                   laatste_keer = greatest(coalesce(s.laatste_keer, :stempel), :stempel)
             where s.id = any(:ids)
            """
        ),
        {"stempel": stempel, "ids": ids},
    )
    return len(gezien)


async def sync(
    session_factory: async_sessionmaker[AsyncSession],
    client: TkClient,
    *,
    base_url: str,
    embedder: EmbeddingProvider | None = None,
    vergaderjaar: str | None = None,
    gewijzigd_sinds: datetime | None = None,
    limit: int | None = None,
    opnieuw: bool = False,
) -> IngestStats:
    """Haal de verslagenlijst op, dedupliceer per vergadering en verwerk ze."""
    metas: list[VerslagMeta] = []
    async for meta in client.iter_verslagen(
        gewijzigd_sinds=gewijzigd_sinds, vergaderjaar=vergaderjaar
    ):
        metas.append(meta)
        if limit is not None and len(metas) >= limit:
            break

    per_vergadering: dict[UUID, list[VerslagMeta]] = {}
    for meta in metas:
        per_vergadering.setdefault(meta.vergadering_id, []).append(meta)

    ingestor = VerslagIngestor(session_factory, client, base_url=base_url, embedder=embedder)
    stats = IngestStats(verslagen_gezien=len(metas))
    for groep in per_vergadering.values():
        gekozen = kies_publicatie(groep)
        if gekozen is None:
            stats = stats.plus(verslagen_overgeslagen=1)
            continue
        if not opnieuw and await _al_verwerkt(session_factory, gekozen):
            stats = stats.plus(verslagen_overgeslagen=1)
            continue
        try:
            chunks, sprekers = await ingestor.ingest(gekozen)
        except Exception:
            stats = stats.plus(fouten=1)
            continue
        stats = stats.plus(verslagen_verwerkt=1, chunks=chunks, sprekers=sprekers)
    return stats


async def _al_verwerkt(
    session_factory: async_sessionmaker[AsyncSession], meta: VerslagMeta
) -> bool:
    async with session_factory() as session:
        rij = await session.execute(
            select(Vergadering.api_gewijzigd_op).where(
                Vergadering.vergadering_id == meta.vergadering_id
            )
        )
        bestaand = rij.scalar_one_or_none()
    return bestaand is not None and bestaand >= meta.api_gewijzigd_op


__all__ = ["IngestStats", "VerslagIngestor", "bron_url", "sync"]
