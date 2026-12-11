"""ORM-tabellen. De fysieke DDL staat in ``db/alembic/versions/0001_init.py``."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from kamerchat.db.base import Base

_TSVECTOR_EXPRESSION = """
to_tsvector(
    'dutch',
    coalesce(spreker_naam, '') || ' ' || coalesce(spreker_fractie, '') || ' ' ||
    coalesce(agendapunt_titel, '') || ' ' || coalesce(agendapunt_onderwerp, '') || ' ' ||
    coalesce(activiteit_soort, '') || ' ' || coalesce(tekst, '')
)
""".strip()


class Vergadering(Base):
    """Eén unieke vergadering, na dedupe van de publicatiestadia."""

    __tablename__ = "vergadering"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    vergadering_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True)
    titel: Mapped[str] = mapped_column(Text, nullable=False)
    soort: Mapped[str] = mapped_column(Text, nullable=False)
    datum: Mapped[date] = mapped_column(Date, nullable=False)
    vergaderjaar: Mapped[str | None] = mapped_column(Text, nullable=True)
    zaal: Mapped[str | None] = mapped_column(Text, nullable=True)
    publicatiestatus: Mapped[str] = mapped_column(Text, nullable=False)
    bron_url: Mapped[str] = mapped_column(Text, nullable=False)
    api_gewijzigd_op: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verwerkt_op: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (Index("ix_vergadering_datum", "datum"),)


class Chunk(Base):
    """Eén spreekbeurt (of agendapunt-inleiding) met alle bronmetadata."""

    __tablename__ = "chunk"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    vergadering_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("vergadering.vergadering_id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    soort: Mapped[str] = mapped_column(Text, nullable=False)
    tekst: Mapped[str] = mapped_column(Text, nullable=False)
    quote_tekst: Mapped[str | None] = mapped_column(Text, nullable=True)
    activiteit_soort: Mapped[str | None] = mapped_column(Text, nullable=True)
    agendapunt_titel: Mapped[str | None] = mapped_column(Text, nullable=True)
    agendapunt_onderwerp: Mapped[str | None] = mapped_column(Text, nullable=True)
    parlisid: Mapped[str | None] = mapped_column(Text, nullable=True)
    spreker_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    spreker_naam: Mapped[str | None] = mapped_column(Text, nullable=True)
    spreker_fractie: Mapped[str | None] = mapped_column(Text, nullable=True)
    spreker_functie: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_voorzitter: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    spreker_zoek: Mapped[str | None] = mapped_column(Text, nullable=True)
    tijd_begin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tijd_eind: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tsv: Mapped[str] = mapped_column(
        TSVECTOR, Computed(_TSVECTOR_EXPRESSION, persisted=True), nullable=False
    )
    # Fysieke breedte staat in de migratie; de ORM hardcodeert hem niet.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(), nullable=True)

    __table_args__ = (
        UniqueConstraint("vergadering_id", "chunk_index", name="uq_chunk_vergadering_index"),
        Index("ix_chunk_tsv", "tsv", postgresql_using="gin"),
        Index(
            "ix_chunk_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_chunk_spreker", "spreker_zoek", postgresql_using="gin"),
        Index("ix_chunk_tijd_begin", "tijd_begin"),
    )


class Spreker(Base):
    """Kamerlid of andere spreker, afgeleid uit de verslagen."""

    __tablename__ = "spreker"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    weergavenaam: Mapped[str] = mapped_column(Text, nullable=False)
    voornaam: Mapped[str | None] = mapped_column(Text, nullable=True)
    achternaam: Mapped[str | None] = mapped_column(Text, nullable=True)
    zoeknaam: Mapped[str] = mapped_column(Text, nullable=False)
    eerste_keer: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    laatste_keer: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SprekerFractie(Base):
    """Fractie van een spreker in een periode."""

    __tablename__ = "spreker_fractie"

    spreker_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("spreker.id", ondelete="CASCADE"), primary_key=True
    )
    fractie: Mapped[str] = mapped_column(Text, primary_key=True)
    van: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    tot: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EmbeddingConfig(Base):
    """Welk embeddingmodel bij deze index hoort."""

    __tablename__ = "embedding_config"

    model: Mapped[str] = mapped_column(Text, primary_key=True)
    dimensie: Mapped[int] = mapped_column(Integer, nullable=False)
    genormaliseerd: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    actief: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    aangemaakt_op: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class IngestRun(Base):
    """Eén ingest-run, met cursor zodat hervatten kan."""

    __tablename__ = "ingest_run"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    bron: Mapped[str] = mapped_column(Text, nullable=False)
    filter: Mapped[str | None] = mapped_column(Text, nullable=True)
    gestart_op: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    geeindigd_op: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    aantal_ok: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    aantal_fout: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cursor: Mapped[str | None] = mapped_column(Text, nullable=True)


class Feedback(Base):
    """Duim omhoog/omlaag bij een antwoord."""

    __tablename__ = "feedback"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    vraag: Mapped[str] = mapped_column(Text, nullable=False)
    antwoord: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    chunk_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid), nullable=False)
    score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    opmerking: Mapped[str | None] = mapped_column(Text, nullable=True)
    gemaakt_op: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
