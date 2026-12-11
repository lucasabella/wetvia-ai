"""Postgres-adapter: full-text én vector, gefuseerd met RRF.

Eén SQL-query haalt de kandidaten op uit twee CTE's — ``fts``
(``websearch_to_tsquery('dutch', ...)`` met ``ts_rank_cd``) en ``vec``
(pgvector ``<=>`` op cosinusafstand) — en telt de reciproke rangen in SQL op.
Daarna volgt in Python de diversiteitsfilter (maximaal drie chunks per spreker,
vier per vergadering) en de knip naar ``k``.

Alle filters zijn hard en gelden in *beide* CTE's: een chunk die buiten het
gevraagde jaar of de gevraagde fractie valt, komt er niet in, ook niet als hij
semantisch beter past.

Gebruikersinvoer gaat altijd via parameters; de SQL zelf is statisch. Let op:
``%`` in de tekst is de pg_trgm-operator, geen placeholder.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from typing import Final
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import RowMapping, bindparam, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kamerchat.db.schema.tables import Chunk, Spreker, Vergadering
from kamerchat.embeddings.ports import EmbeddingProvider
from kamerchat.retrieval.adapters import RetrievalStatistieken, SprekerSuggestie
from kamerchat.retrieval.ports import ChunkMetadata, Filters, ScoredChunk, SourceChunk
from kamerchat.retrieval.rrf import DEFAULT_K

#: Kandidaten per ranker vóór de fusie; de HNSW-index krijgt er evenveel.
_CANDIDATES: Final = 50
#: Diversiteit: maximaal zoveel chunks per spreker in het eindresultaat.
_MAX_PER_SPREKER: Final = 3
#: Diversiteit: maximaal zoveel chunks per vergadering in het eindresultaat.
_MAX_PER_VERGADERING: Final = 4
#: Ondergrens voor pg_trgm-similariteit bij het sprekerfilter.
_SIMILARITY_DREMPEL: Final = 0.4


def _zoekvorm(tekst: str) -> str:
    """Normaliseer zoals ``chunk.spreker_zoek``: kleine letters, geen diakrieten.

    De ingest schrijft zoeknamen op deze manier weg; het filter moet dezelfde
    vorm gebruiken, anders matcht ``%`` nooit.
    """
    ontleed = unicodedata.normalize("NFKD", tekst)
    zonder_diakrieten = "".join(teken for teken in ontleed if not unicodedata.combining(teken))
    return " ".join(zonder_diakrieten.lower().split())


def _like_patroon(tekst: str) -> str:
    """Bouw een ``ilike``-patroon met de jokertekens van de invoer ontsnapt."""
    ontsnapt = tekst.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{ontsnapt}%"


def _dag_start(dag: date) -> datetime:
    """Middernacht UTC van ``dag``; de filters rekenen in hele UTC-dagen."""
    return datetime.combine(dag, time.min, tzinfo=UTC)


def _kolomwaarden(row: RowMapping) -> ChunkMetadata:
    """Lees de metadata-kolommen uit een rij van de vaste selectlijst."""
    vergadering_id: UUID = row["vergadering_id"]
    vergadering_titel: str = row["vergadering_titel"]
    datum: date = row["datum"]
    vergadering_soort: str = row["vergadering_soort"]
    publicatiestatus: str = row["publicatiestatus"]
    bron_url: str = row["bron_url"]
    activiteit_soort: str | None = row["activiteit_soort"]
    agendapunt_titel: str | None = row["agendapunt_titel"]
    agendapunt_onderwerp: str | None = row["agendapunt_onderwerp"]
    spreker_naam: str | None = row["spreker_naam"]
    spreker_fractie: str | None = row["spreker_fractie"]
    spreker_functie: str | None = row["spreker_functie"]
    is_voorzitter: bool = row["is_voorzitter"]
    tijd_begin: datetime | None = row["tijd_begin"]
    return ChunkMetadata(
        vergadering_id=vergadering_id,
        vergadering_titel=vergadering_titel,
        datum=datum,
        vergadering_soort=vergadering_soort,
        publicatiestatus=publicatiestatus,
        bron_url=bron_url,
        activiteit_soort=activiteit_soort,
        agendapunt_titel=agendapunt_titel,
        agendapunt_onderwerp=agendapunt_onderwerp,
        spreker_naam=spreker_naam,
        spreker_fractie=spreker_fractie,
        spreker_functie=spreker_functie,
        is_voorzitter=is_voorzitter,
        tijd_begin=tijd_begin,
    )


def _source_chunk(row: RowMapping) -> SourceChunk:
    """Bouw een chunk met metadata uit een rij."""
    chunk_id: UUID = row["chunk_id"]
    tekst: str = row["tekst"]
    return SourceChunk(chunk_id=chunk_id, tekst=tekst, metadata=_kolomwaarden(row))


_METADATA_COLUMNS: Final = """\
        c.id as chunk_id,
        c.tekst,
        v.vergadering_id,
        v.titel as vergadering_titel,
        v.datum,
        v.soort as vergadering_soort,
        v.publicatiestatus,
        v.bron_url,
        c.activiteit_soort,
        c.agendapunt_titel,
        c.agendapunt_onderwerp,
        c.spreker_naam,
        c.spreker_fractie,
        c.spreker_functie,
        c.is_voorzitter,
        c.tijd_begin"""

_SEARCH_SQL: Final = """
with q as (
    select websearch_to_tsquery('dutch', :query) as tsq,
           cast(:embedding as vector) as qvec
),
fts as (
    select c.id as chunk_id,
           row_number() over (order by ts_rank_cd(c.tsv, q.tsq) desc, c.id) as rang
    from chunk c
    {fts_join}
    cross join q
    where c.tsv @@ q.tsq
      {fts_filters}
    order by ts_rank_cd(c.tsv, q.tsq) desc, c.id
    limit :candidates
),
vec as (
    select c.id as chunk_id,
           row_number() over (order by c.embedding <=> q.qvec, c.id) as rang,
           c.embedding <=> q.qvec as afstand
    from chunk c
    {vec_join}
    cross join q
    where c.embedding is not null
      {vec_filters}
    order by c.embedding <=> q.qvec, c.id
    limit :candidates
),
fusie as (
    select r.chunk_id,
           sum(1::float8 / (:rrf_k + r.rang)) as score
    from (select chunk_id, rang from fts union all select chunk_id, rang from vec) r
    group by r.chunk_id
)
select
{kolommen},
    f.score,
    case when vec.afstand is null then null else 1 - vec.afstand end as top_cosine
from fusie f
join chunk c on c.id = f.chunk_id
join vergadering v on v.vergadering_id = c.vergadering_id
left join vec on vec.chunk_id = f.chunk_id
order by f.score desc, c.id"""

_SOURCE_SQL: Final = f"""\
select
{_METADATA_COLUMNS}
from chunk c
join vergadering v on v.vergadering_id = c.vergadering_id
where c.id = :chunk_id"""

_SPREKERS_SQL: Final = """
with kandidaten as (
    select k.naam,
           max(k.gelijkenis) as gelijkenis
    from (
        select s.weergavenaam as naam,
               similarity(s.zoeknaam, :zoek) as gelijkenis
        from spreker s
        where s.zoeknaam % :zoek
           or s.zoeknaam ilike :patroon
        union all
        select c.spreker_naam as naam,
               similarity(c.spreker_zoek, :zoek) as gelijkenis
        from chunk c
        where c.spreker_naam is not null
          and c.spreker_zoek is not null
          and (c.spreker_zoek % :zoek
               or c.spreker_zoek ilike :patroon)
    ) k
    group by k.naam
    order by max(k.gelijkenis) desc, k.naam
    limit :limiet
)
select
    k.naam,
    coalesce(
        (
            select sf.fractie
            from spreker s2
            join spreker_fractie sf on sf.spreker_id = s2.id
            where s2.weergavenaam = k.naam
            order by sf.tot desc nulls first, sf.van desc
            limit 1
        ),
        (
            select c2.spreker_fractie
            from chunk c2
            where c2.spreker_naam = k.naam
              and c2.spreker_fractie is not null
            group by c2.spreker_fractie
            order by count(*) desc, c2.spreker_fractie
            limit 1
        )
    ) as fractie,
    (
        select count(*)
        from chunk c3
        where c3.spreker_naam = k.naam
    ) as aantal
from kandidaten k
order by k.gelijkenis desc, k.naam"""


def _filter_conditions(filters: Filters) -> tuple[tuple[str, ...], dict[str, object], bool]:
    """Vertaal harde filters naar SQL-voorwaarden en parameters.

    :return: de voorwaarden (zonder ``and``), de parameters en of de query de
        tabel ``vergadering`` moet joinen.
    """
    voorwaarden: list[str] = []
    params: dict[str, object] = {}

    if filters.van is not None:
        voorwaarden.append("c.tijd_begin >= :vanaf")
        params["vanaf"] = _dag_start(filters.van)
    if filters.tot is not None:
        voorwaarden.append("c.tijd_begin < :tot_eind")
        params["tot_eind"] = _dag_start(filters.tot + timedelta(days=1))
    if filters.fractie is not None and filters.fractie.strip():
        voorwaarden.append("c.spreker_fractie = :fractie")
        params["fractie"] = filters.fractie.strip()

    spreker = _zoekvorm(filters.spreker) if filters.spreker is not None else ""
    if spreker:
        voorwaarden.append(
            "(c.spreker_zoek % :spreker_zoek"
            f" or similarity(c.spreker_zoek, :spreker_zoek) > {_SIMILARITY_DREMPEL})"
        )
        params["spreker_zoek"] = spreker

    soort = filters.vergadering_soort.strip() if filters.vergadering_soort else ""
    if soort:
        voorwaarden.append("v.soort = :vergadering_soort")
        params["vergadering_soort"] = soort

    return tuple(voorwaarden), params, bool(soort)


def _where(voorwaarden: tuple[str, ...]) -> str:
    """Plak voorwaarden achter ``where``/``and``; leeg blijft leeg."""
    return "\n      ".join(f"and {voorwaarde}" for voorwaarde in voorwaarden)


def _diversify(kandidaten: list[ScoredChunk], k: int) -> list[ScoredChunk]:
    """Beperk het aantal chunks per spreker en per vergadering.

    De eerste ronde houdt de rangorde van de fusie aan en slaat chunks over die
    boven de limiet zitten. Als er daarna minder dan ``k`` overblijft, wordt
    aangevuld met de overgeslagen chunks, zodat ``k`` gehaald wordt zodra er
    genoeg kandidaten zijn. Het resultaat staat weer op score.
    """
    per_spreker: Counter[str] = Counter()
    per_vergadering: Counter[UUID] = Counter()
    gekozen: list[ScoredChunk] = []
    overschot: list[ScoredChunk] = []

    for kandidaat in kandidaten:
        spreker = kandidaat.source.metadata.spreker_naam
        vergadering = kandidaat.source.metadata.vergadering_id
        spreker_vol = spreker is not None and per_spreker[spreker] >= _MAX_PER_SPREKER
        if (
            len(gekozen) < k
            and not spreker_vol
            and (per_vergadering[vergadering] < _MAX_PER_VERGADERING)
        ):
            gekozen.append(kandidaat)
            if spreker is not None:
                per_spreker[spreker] += 1
            per_vergadering[vergadering] += 1
        else:
            overschot.append(kandidaat)

    for kandidaat in overschot:
        if len(gekozen) >= k:
            break
        gekozen.append(kandidaat)

    gekozen.sort(key=lambda chunk: (-chunk.score, str(chunk.source.chunk_id)))
    return gekozen


class PgRetriever:
    """Hybride zoeker op Postgres: FTS + pgvector, gefuseerd met RRF."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embedder: EmbeddingProvider,
        *,
        ef_search: int = 100,
    ) -> None:
        """Maak de adapter.

        :param session_factory: fabriek van AsyncSession's; de adapter beheert
            zijn eigen transacties en laat de sessie na elk verzoek vrij.
        :param embedder: provider die de query vectoriseert (``kind='query'``).
        :param ef_search: ``hnsw.ef_search`` per transactie. Wordt opgehoogd tot
            het aantal kandidaten, omdat pgvector anders weigert: de
            HNSW-instelling moet minstens zo groot zijn als de LIMIT.
        """
        self._sessions = session_factory
        self._embedder = embedder
        self._ef_search = ef_search

    async def _zet_ef_search(self, session: AsyncSession, ef_search: int) -> None:
        """Zet ``hnsw.ef_search`` voor deze transactie.

        ``SET LOCAL`` kan geen parameters aan; ``set_config`` met ``is_local``
        wel, en blijft binnen de transactie.
        """
        await session.execute(
            text("select set_config('hnsw.ef_search', :waarde, true)"),
            {"waarde": str(max(ef_search, 1))},
        )

    async def _embed_query(self, query: str) -> list[float]:
        """Vectoriseer de zoekvraag; controleer dat de breedte klopt."""
        vectoren = await self._embedder.embed([query], kind="query")
        if not vectoren:
            raise RuntimeError("de embedder gaf geen vector terug")
        vector = vectoren[0]
        if len(vector) != self._embedder.dimension:
            raise RuntimeError(
                f"queryvector heeft {len(vector)} dimensies, verwacht {self._embedder.dimension}"
            )
        return vector

    async def search(
        self, query: str, *, k: int = 50, filters: Filters | None = None
    ) -> list[ScoredChunk]:
        """Zoek chunks met full-text én vector, gefuseerd met RRF.

        ``filters.tot`` is inclusief: de hele dag van ``tot`` doet mee.
        """
        if k < 1 or not query.strip():
            return []

        vector = await self._embed_query(query)
        voorwaarden, params, met_vergadering = _filter_conditions(filters or Filters())
        join = (
            "join vergadering v on v.vergadering_id = c.vergadering_id" if met_vergadering else ""
        )
        where = _where(voorwaarden)
        candidates = max(_CANDIDATES, k)

        statement = text(
            _SEARCH_SQL.format(
                kolommen=_METADATA_COLUMNS,
                fts_join=join,
                vec_join=join,
                fts_filters=where,
                vec_filters=where,
            )
        ).bindparams(bindparam("embedding", type_=Vector()))
        params.update(
            {
                "query": query,
                "embedding": vector,
                "candidates": candidates,
                "rrf_k": DEFAULT_K,
            }
        )

        async with self._sessions() as session, session.begin():
            await self._zet_ef_search(session, max(self._ef_search, candidates))
            result = await session.execute(statement, params)
            rows = result.mappings().all()

        return _diversify([self._scored_chunk(row) for row in rows], k)

    @staticmethod
    def _scored_chunk(row: RowMapping) -> ScoredChunk:
        """Bouw een gescoord resultaat uit een rij van de zoekquery."""
        score: float = row["score"]
        top_cosine: float | None = row["top_cosine"]
        return ScoredChunk(source=_source_chunk(row), score=score, top_cosine=top_cosine)

    async def get_source(self, chunk_id: UUID) -> SourceChunk | None:
        """Haal één chunk met metadata op, of ``None`` als die niet bestaat."""
        async with self._sessions() as session:
            result = await session.execute(text(_SOURCE_SQL), {"chunk_id": chunk_id})
            row = result.mappings().first()
        if row is None:
            return None
        return _source_chunk(row)

    async def sprekers_suggestie(self, prefix: str, limit: int = 10) -> list[SprekerSuggestie]:
        """Zoek sprekers op (een deel van) hun naam, voor de autocomplete.

        Matcht zowel op ``spreker.zoeknaam`` als op ``chunk.spreker_zoek`` met
        pg_trgm (``%``) en een ``ilike``-prefix, zodat ook een half woord werkt.
        """
        zoek = _zoekvorm(prefix)
        if not zoek:
            return []
        async with self._sessions() as session:
            result = await session.execute(
                text(_SPREKERS_SQL),
                {"zoek": zoek, "patroon": _like_patroon(zoek), "limiet": max(limit, 1)},
            )
            rows = result.mappings().all()
        suggesties: list[SprekerSuggestie] = []
        for row in rows:
            naam: str = row["naam"]
            fractie: str | None = row["fractie"]
            aantal: int = int(row["aantal"])
            suggesties.append(SprekerSuggestie(naam=naam, fractie=fractie, aantal=aantal))
        return suggesties

    async def statistieken(self) -> RetrievalStatistieken:
        """Tel het corpus: vergaderingen, chunks, sprekers, periode en vectoren."""
        statement = select(
            select(func.count()).select_from(Vergadering).scalar_subquery().label("vergaderingen"),
            select(func.count()).select_from(Chunk).scalar_subquery().label("chunks"),
            select(func.count()).select_from(Spreker).scalar_subquery().label("sprekers"),
            select(func.min(Vergadering.datum)).scalar_subquery().label("van"),
            select(func.max(Vergadering.datum)).scalar_subquery().label("tot"),
            select(func.count())
            .select_from(Chunk)
            .where(Chunk.embedding.is_not(None))
            .scalar_subquery()
            .label("geembed"),
            select(func.max(Vergadering.verwerkt_op)).scalar_subquery().label("laatste"),
        )
        async with self._sessions() as session:
            row = (await session.execute(statement)).mappings().one()

        vergaderingen: int = int(row["vergaderingen"])
        chunks: int = int(row["chunks"])
        sprekers: int = int(row["sprekers"])
        van: date | None = row["van"]
        tot: date | None = row["tot"]
        geembed: int = int(row["geembed"])
        laatste: datetime | None = row["laatste"]
        return RetrievalStatistieken(
            vergaderingen=vergaderingen,
            chunks=chunks,
            sprekers=sprekers,
            van=van,
            tot=tot,
            geembed=geembed,
            laatste_verwerkt_op=laatste,
        )


__all__ = ["PgRetriever"]
