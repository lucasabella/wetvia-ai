"""PostgreSQL hybrid retrieval using Dutch FTS, pgvector, and RRF."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Mapping
from datetime import date, datetime
from math import isfinite, sqrt
from typing import Any, cast
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from wetvia.core import named_provision
from wetvia.embeddings import Embedder, format_query_input
from wetvia.retrieval.hybrid import (
    QUERY_INSTRUCTION,
    extract_article_references,
    lexical_query,
    related_terms,
)
from wetvia.retrieval.ports import (
    ArticleStatus,
    LegalStatus,
    RegulationCoverage,
    ScoredChunk,
    SearchMode,
    SourceDocument,
    SourceMetadata,
)
from wetvia.retrieval.rrf import ARTICLE_MATCH_BOOST, RRF_K, reciprocal_rank_score

_VECTOR_TYPE = re.compile(r"vector\((\d+)\)")
_EMBEDDING_SPACE_SQL = text(
    """
    SELECT config.model_id, config.dimension,
           format_type(attribute.atttypid, attribute.atttypmod) AS vector_type
    FROM pg_attribute AS attribute
    LEFT JOIN embedding_config AS config ON config.id = 1
    WHERE attribute.attrelid = 'chunk'::regclass
      AND attribute.attname = 'embedding'
      AND NOT attribute.attisdropped
    """
)

_SEARCH_SQL = text(
    """
    WITH query_terms AS (
        SELECT websearch_to_tsquery('dutch', :query) AS tsquery
    ),
    strict_hits AS (
        SELECT chunk.id,
               ts_rank_cd(chunk.tsv, query_terms.tsquery) AS relevance
        FROM chunk
        CROSS JOIN query_terms
        WHERE chunk.tsv @@ query_terms.tsquery
          AND chunk.artikel_status <> 'vervallen'
          AND lower(btrim(chunk.tekst)) NOT IN ('[vervallen]', '[gereserveerd]')
          AND (:include_future OR chunk.geldig_vanaf <= :peildatum)
          AND (chunk.geldig_tot IS NULL OR chunk.geldig_tot >= :peildatum)
          AND :mode IN ('fts', 'hybrid')
        ORDER BY lower(btrim(chunk.artikel)) = ANY(CAST(:article_refs AS text[])) DESC,
                 relevance DESC, chunk.id ASC
        LIMIT 30
    ),
    -- Only back off when all terms together yield nothing. Compute document
    -- frequency within the eligible corpus, not over expired or future states.
    terms AS (
        SELECT DISTINCT plainto_tsquery('dutch', term) AS term_query
        FROM unnest(CAST(:related AS text[])) AS term
        WHERE NOT EXISTS (SELECT 1 FROM strict_hits)
    ),
    matches AS (
        SELECT chunk.id, count(*) OVER (PARTITION BY term_query) AS frequency,
               ts_rank_cd(chunk.tsv, term_query, 32) AS strength
        FROM terms JOIN chunk ON chunk.tsv @@ terms.term_query
        WHERE chunk.artikel_status <> 'vervallen'
          AND lower(btrim(chunk.tekst)) NOT IN ('[vervallen]', '[gereserveerd]')
          AND (:include_future OR chunk.geldig_vanaf <= :peildatum)
          AND (chunk.geldig_tot IS NULL OR chunk.geldig_tot >= :peildatum)
    ),
    related_hits AS (
        SELECT id, sum((1.0 + strength) / ln(2.0 + frequency)) AS relevance
        FROM matches
        GROUP BY id
        HAVING count(*) >= 2 OR min(frequency) <= 10
        ORDER BY relevance DESC, id ASC
        LIMIT 30
    ),
    fts_candidates AS (
        SELECT * FROM strict_hits
        UNION ALL
        SELECT * FROM related_hits
    ),
    fts_ranked AS (
        SELECT id,
               row_number() OVER (ORDER BY relevance DESC, id ASC) AS position
        FROM fts_candidates
    ),
    vector_candidates AS (
        SELECT chunk.id,
               chunk.embedding <=> CAST(:query_vector AS vector) AS distance
        FROM chunk
        WHERE chunk.embedding IS NOT NULL
          AND chunk.artikel_status <> 'vervallen'
          AND lower(btrim(chunk.tekst)) NOT IN ('[vervallen]', '[gereserveerd]')
          AND (:include_future OR chunk.geldig_vanaf <= :peildatum)
          AND (chunk.geldig_tot IS NULL OR chunk.geldig_tot >= :peildatum)
          AND :mode IN ('vector', 'hybrid')
        ORDER BY distance ASC, chunk.id ASC
        LIMIT 30
    ),
    vector_ranked AS (
        SELECT id,
               row_number() OVER (ORDER BY distance ASC, id ASC) AS position
        FROM vector_candidates
    ),
    candidate_ids AS (
        SELECT id FROM fts_ranked
        UNION
        SELECT id FROM vector_ranked
    ),
    fused_scores AS (
        SELECT ranked.id,
               sum(1.0 / (:rrf_k + ranked.position)) AS rrf_score
        FROM (
            SELECT id, position FROM fts_ranked
            UNION ALL
            SELECT id, position FROM vector_ranked
        ) AS ranked
        GROUP BY ranked.id
    )
    SELECT chunk.id AS chunk_id,
           chunk.tekst,
           chunk.bwb_id,
           chunk.regeling_titel,
           chunk.artikel,
           chunk.lid,
           chunk.onderdeel,
           chunk.opschrift,
           chunk.kop_pad,
           chunk.bron_url,
           chunk.toestand_url,
           chunk.geldig_vanaf,
           chunk.geldig_tot,
           chunk.artikel_status,
           CASE
               WHEN chunk.artikel_status = 'vervallen'
                    OR (chunk.geldig_tot IS NOT NULL AND chunk.geldig_tot < :peildatum)
                   THEN 'vervallen'
               WHEN chunk.geldig_vanaf > :peildatum THEN 'toekomstig'
               ELSE 'geldend'
           END AS effective_status,
           CASE
               WHEN :mode = 'fts' THEN coalesce(fts_candidates.relevance, 0.0)
               WHEN :mode = 'vector' THEN coalesce(1.0 - vector_candidates.distance, 0.0)
               ELSE coalesce(fused_scores.rrf_score, 0.0)
                    + CASE
                          WHEN lower(btrim(chunk.artikel)) = ANY(CAST(:article_refs AS text[]))
                              THEN :article_boost
                          ELSE 0.0
                      END
           END AS score
    FROM candidate_ids
    JOIN chunk ON chunk.id = candidate_ids.id
    LEFT JOIN fts_candidates ON fts_candidates.id = chunk.id
    LEFT JOIN vector_candidates ON vector_candidates.id = chunk.id
    LEFT JOIN fused_scores ON fused_scores.id = chunk.id
    ORDER BY (:mode = 'fts' AND lower(btrim(chunk.artikel)) =
              ANY(CAST(:article_refs AS text[]))) DESC, score DESC, chunk.id ASC
    LIMIT :limit
    """
)

_SOURCE_FIELDS = """
    SELECT chunk.id AS chunk_id,
           chunk.tekst,
           chunk.bwb_id,
           chunk.regeling_titel,
           chunk.artikel,
           chunk.lid,
           chunk.onderdeel,
           chunk.opschrift,
           chunk.kop_pad,
           chunk.bron_url,
           chunk.toestand_url,
           chunk.geldig_vanaf,
           chunk.geldig_tot,
           chunk.artikel_status,
           CASE
               WHEN chunk.artikel_status = 'vervallen'
                    OR (chunk.geldig_tot IS NOT NULL AND chunk.geldig_tot < :peildatum)
                   THEN 'vervallen'
               WHEN chunk.geldig_vanaf > :peildatum THEN 'toekomstig'
               ELSE 'geldend'
           END AS effective_status
    FROM chunk
    """
_SOURCE_SQL = text(_SOURCE_FIELDS + " WHERE chunk.id = :chunk_id")
_ARTICLES_SQL = text(
    _SOURCE_FIELDS
    + """
    WHERE chunk.bwb_id = :bwb_id AND chunk.artikel = ANY(CAST(:numbers AS text[]))
      AND (:include_future OR chunk.geldig_vanaf <= :peildatum)
      AND (chunk.geldig_tot IS NULL OR chunk.geldig_tot >= :peildatum)
      AND chunk.artikel_status = 'geldend'
      AND lower(btrim(chunk.tekst)) NOT IN ('[vervallen]', '[gereserveerd]')
    ORDER BY array_position(CAST(:numbers AS text[]), chunk.artikel),
             chunk.geldig_vanaf, chunk.lid NULLS FIRST, chunk.onderdeel NULLS FIRST, chunk.id
"""
)


_COVERAGE_SQL = text(
    """
    WITH versions AS (
        SELECT bwb_id, count(*) AS versies,
               CASE WHEN count(*)=1 THEN min(geldig_vanaf) END AS geldig_vanaf,
               CASE WHEN count(*)=1 THEN min(geldig_tot) END AS geldig_tot,
               max(modified) AS bron_gewijzigd
        FROM toestand
        WHERE geldig_vanaf <= :peildatum AND (geldig_tot IS NULL OR geldig_tot >= :peildatum)
        GROUP BY bwb_id
    ), indexed AS (
        SELECT bwb_id, count(*) AS fragmenten, count(embedding) AS met_embedding
        FROM chunk
        WHERE artikel_status = 'geldend'
          AND geldig_vanaf <= :peildatum AND (geldig_tot IS NULL OR geldig_tot >= :peildatum)
          AND lower(btrim(tekst)) NOT IN ('', '[vervallen]', '[gereserveerd]')
        GROUP BY bwb_id
    )
    SELECT r.bwb_id, r.titel, v.geldig_vanaf, v.geldig_tot, v.bron_gewijzigd,
           coalesce(v.versies, 0) AS versies, coalesce(i.fragmenten, 0) AS fragmenten,
           coalesce(i.met_embedding, 0) AS met_embedding
    FROM regeling r
    LEFT JOIN versions v ON v.bwb_id=r.bwb_id
    LEFT JOIN indexed i ON i.bwb_id=r.bwb_id
    ORDER BY r.bwb_id
    """
)


class PgHybridRetriever:
    """Search PostgreSQL using one FTS/vector CTE query and an injected embedder."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        embedder: Embedder,
        *,
        query_instruction: str = QUERY_INSTRUCTION,
    ) -> None:
        if not query_instruction.strip():
            raise ValueError("query instruction must not be empty")
        self._sessions = sessions
        self._embedder = embedder
        self._query_instruction = query_instruction

    async def search(
        self,
        query: str,
        peildatum: date,
        k: int = 8,
        *,
        include_future: bool = False,
        mode: SearchMode = "hybrid",
    ) -> list[ScoredChunk]:
        if not query.strip():
            raise ValueError("query must not be empty")
        if not 1 <= k <= 60:
            raise ValueError("k must be between 1 and 60")
        if mode not in {"fts", "vector", "hybrid"}:
            raise ValueError("mode must be one of: fts, vector, hybrid")

        # A named provision has a deterministic scope. Do not rank similar
        # numbers in other laws when that provision is missing or repealed.
        target = named_provision(query) if mode != "vector" else None
        if target is not None:
            exact = await self.articles(
                target.bwb_id, (target.artikel,), peildatum, include_future=include_future
            )
            return [
                ScoredChunk(
                    source=doc,
                    score=reciprocal_rank_score(rank) + ARTICLE_MATCH_BOOST
                    if mode == "hybrid"
                    else 1.0,
                )
                for rank, doc in enumerate(exact[:k], 1)
            ]

        query_vector: list[float] | None = None
        if mode != "fts":
            await self._validate_embedding_space()
            formatted_query = format_query_input(self._query_instruction, query)
            vectors = await asyncio.to_thread(self._embedder.embed, [formatted_query])
            query_vector = _validate_query_vector(
                vectors,
                expected_dimension=self._embedder.dimension,
            )
        terms = lexical_query(query) if mode == "hybrid" else query
        article_refs = list(extract_article_references(query.strip().split("\n")[-1]))
        async with self._sessions() as session:
            rows = (
                await session.execute(
                    _SEARCH_SQL,
                    {
                        "query": terms,
                        "related": related_terms(terms) if mode != "vector" else [],
                        "query_vector": None if query_vector is None else str(query_vector),
                        "peildatum": peildatum,
                        "include_future": include_future,
                        "mode": mode,
                        "article_refs": article_refs,
                        "article_boost": ARTICLE_MATCH_BOOST,
                        "rrf_k": RRF_K,
                        "limit": k,
                    },
                )
            ).mappings()
            return [
                ScoredChunk(
                    source=_source_from_row(row),
                    score=float(row["score"]),
                )
                for row in rows
            ]

    async def coverage(self, peildatum: date) -> list[RegulationCoverage]:
        async with self._sessions() as session:
            rows = (await session.execute(_COVERAGE_SQL, {"peildatum": peildatum})).mappings()
            return [RegulationCoverage(**dict(row)) for row in rows]

    async def snapshot(self, peildatum: date) -> list[SourceDocument]:
        sql = text(
            _SOURCE_FIELDS
            + """
            WHERE chunk.geldig_vanaf <= :peildatum
              AND (chunk.geldig_tot IS NULL OR chunk.geldig_tot >= :peildatum)
              AND chunk.artikel_status = 'geldend'
              AND lower(btrim(chunk.tekst)) NOT IN ('', '[vervallen]', '[gereserveerd]')
            ORDER BY chunk.bwb_id, chunk.artikel, chunk.lid, chunk.onderdeel, chunk.id
        """
        )
        async with self._sessions() as session:
            rows = (await session.execute(sql, {"peildatum": peildatum})).mappings()
            return [_source_from_row(row) for row in rows]

    async def articles(
        self,
        bwb_id: str,
        numbers: tuple[str, ...],
        peildatum: date,
        *,
        include_future: bool = False,
    ) -> list[SourceDocument]:
        async with self._sessions() as session:
            rows = (
                await session.execute(
                    _ARTICLES_SQL,
                    {
                        "bwb_id": bwb_id,
                        "numbers": list(numbers),
                        "peildatum": peildatum,
                        "include_future": include_future,
                    },
                )
            ).mappings()
            return [_source_from_row(row) for row in rows]

    async def get_source(
        self,
        chunk_id: UUID,
        *,
        peildatum: date | None = None,
    ) -> SourceDocument | None:
        async with self._sessions() as session:
            row = (
                (
                    await session.execute(
                        _SOURCE_SQL,
                        {
                            "chunk_id": chunk_id,
                            "peildatum": peildatum
                            or datetime.now(ZoneInfo("Europe/Amsterdam")).date(),
                        },
                    )
                )
                .mappings()
                .one_or_none()
            )
        return None if row is None else _source_from_row(row)

    async def _validate_embedding_space(self) -> None:
        async with self._sessions() as session:
            row = (await session.execute(_EMBEDDING_SPACE_SQL)).mappings().one_or_none()
            if row is None:
                raise RuntimeError("PostgreSQL chunk.embedding column is missing")

            model_id = row["model_id"]
            dimension = row["dimension"]
            type_name = row["vector_type"]
        match = _VECTOR_TYPE.fullmatch(type_name or "")
        if match is None:
            raise RuntimeError("chunk.embedding must use a fixed-dimension PostgreSQL vector type")
        database_dimension = int(match.group(1))
        if model_id is None or dimension is None:
            raise ValueError("embedding_config is missing; embed the corpus before searching")
        if model_id != self._embedder.model_id or dimension != self._embedder.dimension:
            raise ValueError(
                f"stored vectors use {model_id!r} at dimension {dimension}; configured query "
                f"embedder is {self._embedder.model_id!r} at dimension {self._embedder.dimension}"
            )
        if database_dimension != self._embedder.dimension:
            raise ValueError(
                f"PostgreSQL chunk.embedding uses Vector({database_dimension}); configured query "
                f"embedder dimension is {self._embedder.dimension}"
            )


def _validate_query_vector(vectors: list[list[float]], *, expected_dimension: int) -> list[float]:
    if len(vectors) != 1:
        raise ValueError(f"query embedder returned {len(vectors)} vectors for one query")
    vector = [float(value) for value in vectors[0]]
    if len(vector) != expected_dimension:
        raise ValueError(
            f"query embedder returned dimension {len(vector)}; expected {expected_dimension}"
        )
    if not all(isfinite(value) for value in vector):
        raise ValueError("query embedder returned a non-finite value")
    norm = sqrt(sum(value * value for value in vector))
    if norm == 0 or abs(norm - 1.0) > 1e-3:
        raise ValueError("query embedder must return a unit-normalized vector")
    return vector


def _source_from_row(row: Mapping[Any, Any]) -> SourceDocument:
    metadata = SourceMetadata(
        bwb_id=str(row["bwb_id"]),
        regeling_titel=str(row["regeling_titel"]),
        artikel=str(row["artikel"]),
        lid=cast(str | None, row["lid"]),
        onderdeel=cast(str | None, row["onderdeel"]),
        opschrift=cast(str | None, row["opschrift"]),
        kop_pad=str(row["kop_pad"]),
        bron_url=str(row["bron_url"]),
        toestand_url=str(row["toestand_url"]),
        geldig_vanaf=cast(date, row["geldig_vanaf"]),
        geldig_tot=cast(date | None, row["geldig_tot"]),
        status=cast(LegalStatus, row["effective_status"]),
        artikel_status=cast(ArticleStatus, row["artikel_status"]),
    )
    return SourceDocument(
        chunk_id=cast(UUID, row["chunk_id"]),
        tekst=str(row["tekst"]),
        metadata=metadata,
    )


__all__ = ["PgHybridRetriever"]
