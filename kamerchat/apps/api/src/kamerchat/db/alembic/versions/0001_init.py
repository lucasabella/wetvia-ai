"""Initial schema: vergadering, chunk, spreker, embedding_config, ingest_run, feedback.

Revision ID: 0001_init
Revises:
Create Date: 2026-12-04
"""

from __future__ import annotations

from alembic import op

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

# De fysieke vectorbreedte staat hier en niet in de ORM. Wil je een ander
# embeddingmodel met een andere dimensie, dan hoort daar een eigen migratie bij;
# check_database() weigert te starten als deze breedte en embedding_config uit
# elkaar lopen.
EMBEDDING_DIMENSION = 1024

_UPGRADE: tuple[str, ...] = (
    "create extension if not exists vector",
    "create extension if not exists pg_trgm",
    """
    create table vergadering (
        id                uuid primary key,
        vergadering_id    uuid not null unique,
        titel             text not null,
        soort             text not null,
        datum             date not null,
        vergaderjaar      text,
        zaal              text,
        publicatiestatus  text not null,
        bron_url          text not null,
        api_gewijzigd_op  timestamptz not null,
        verwerkt_op       timestamptz not null default now()
    )
    """,
    "create index ix_vergadering_datum on vergadering (datum)",
    f"""
    create table chunk (
        id                    uuid primary key,
        vergadering_id        uuid not null
                              references vergadering(vergadering_id) on delete cascade,
        chunk_index           integer not null,
        soort                 text not null,
        tekst                 text not null,
        quote_tekst           text,
        activiteit_soort      text,
        agendapunt_titel      text,
        agendapunt_onderwerp  text,
        parlisid              text,
        spreker_id            uuid,
        spreker_naam          text,
        spreker_fractie       text,
        spreker_functie       text,
        is_voorzitter         boolean not null default false,
        spreker_zoek          text,
        tijd_begin            timestamptz,
        tijd_eind             timestamptz,
        tsv                   tsvector generated always as (
                                  to_tsvector('dutch',
                                      coalesce(spreker_naam, '') || ' ' ||
                                      coalesce(spreker_fractie, '') || ' ' ||
                                      coalesce(agendapunt_titel, '') || ' ' ||
                                      coalesce(agendapunt_onderwerp, '') || ' ' ||
                                      coalesce(activiteit_soort, '') || ' ' ||
                                      coalesce(tekst, ''))
                              ) stored,
        embedding             vector({EMBEDDING_DIMENSION}),
        constraint uq_chunk_vergadering_index unique (vergadering_id, chunk_index)
    )
    """,
    "create index ix_chunk_tsv on chunk using gin (tsv)",
    "create index ix_chunk_embedding on chunk using hnsw (embedding vector_cosine_ops)",
    "create index ix_chunk_spreker on chunk using gin (spreker_zoek gin_trgm_ops)",
    "create index ix_chunk_tijd_begin on chunk (tijd_begin)",
    "create index ix_chunk_vergadering on chunk (vergadering_id)",
    """
    create table spreker (
        id             uuid primary key,
        weergavenaam   text not null,
        voornaam       text,
        achternaam     text,
        zoeknaam       text not null,
        eerste_keer    timestamptz,
        laatste_keer   timestamptz
    )
    """,
    "create index ix_spreker_zoeknaam on spreker using gin (zoeknaam gin_trgm_ops)",
    """
    create table spreker_fractie (
        spreker_id  uuid not null references spreker(id) on delete cascade,
        fractie     text not null,
        van         timestamptz not null,
        tot         timestamptz,
        primary key (spreker_id, fractie, van)
    )
    """,
    """
    create table embedding_config (
        model          text primary key,
        dimensie       integer not null,
        genormaliseerd boolean not null default true,
        actief         boolean not null default false,
        aangemaakt_op  timestamptz not null default now()
    )
    """,
    """
    create table ingest_run (
        id             uuid primary key,
        bron           text not null,
        filter         text,
        gestart_op     timestamptz not null default now(),
        geeindigd_op   timestamptz,
        aantal_ok      integer not null default 0,
        aantal_fout    integer not null default 0,
        cursor         text
    )
    """,
    """
    create table feedback (
        id          uuid primary key,
        vraag       text not null,
        antwoord    jsonb not null,
        chunk_ids   uuid[] not null,
        score       smallint not null,
        opmerking   text,
        gemaakt_op  timestamptz not null default now()
    )
    """,
)

_DOWNGRADE: tuple[str, ...] = (
    "drop table if exists feedback",
    "drop table if exists ingest_run",
    "drop table if exists embedding_config",
    "drop table if exists spreker_fractie",
    "drop table if exists spreker",
    "drop table if exists chunk",
    "drop table if exists vergadering",
)


def upgrade() -> None:
    for statement in _UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE:
        op.execute(statement)
