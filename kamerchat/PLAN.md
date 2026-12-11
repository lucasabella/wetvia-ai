# Kamerchat — implementatieplan

*Status: plan. Peildatum: 4 december 2026. Alle cijfers in dit document komen uit live queries op de Tweede Kamer Open Data API, uitgevoerd op die datum.*

---

## 1. Wat we bouwen

Een chatassistent waarmee je vragen stelt over **wat er in de Tweede Kamer is gezegd**: plenaire debatten en commissievergaderingen, vanaf 2013 tot nu. Elk antwoord verwijst naar de spreker, de fractie, de vergadering, de datum en het tijdstip, met een link naar het officiële verslag.

Voorbeeldvragen die v1 moet kunnen beantwoorden:

| Vraagtype | Voorbeeld |
|---|---|
| Uitspraak van een persoon | "Wat zei Wilders over asiel in het debat van 12 juni 2024?" |
| Standpunt van een fractie | "Wat was het standpunt van D66 over de Spreidingswet?" |
| Tijdlijn | "Wanneer is er voor het eerst over stikstof gedebatteerd na 2019?" |
| Procedure | "Wat gebeurde er in de regeling van werkzaamheden van 3 oktober 2018?" |
| Agendapunt | "Welke onderwerpen stonden op de agenda van de AFB van 2018?" |
| Niets-bestaand | "Wat zei Mark Rutte over de vuurwerkramp in 1998?" → moet zeggen dat het buiten de bron valt |

**Buiten scope voor v1:** moties/amendementen/wetsvoorstellen als documenten (dat zijn PDF's), de actuele geldende wetgeving, stemuitslagen per fractie, en alles vóór 2013.

**Waarom alleen verslagen:** de verslagen komen als gestructureerde XML met spreker, fractie, agendapunt en tijdstempel. Geen OCR, geen PDF-extractie, en "wie zei wat" is direct uit de bron af te leiden. Dat is precies de vraag die een Kamer-chat interessant maakt.

### Wat je uit `wetvia-ai` hergebruikt

Wetvia is géén trainbare LLM; het is al een RAG-systeem. Deze onderdelen zijn bewezen en verhuizen mee:

| Onderdeel | Bron in wetvia | Aanpassing |
|---|---|---|
| Hybride retrieval (FTS + pgvector + RRF) | `apps/api/src/wetvia/retrieval/` | Filters vervangen: geen `peildatum`, wél spreker/fractie/periode |
| Retrieval-poort + pg-adapter | `retrieval/ports.py`, `adapters/pg.py` | `ScoredChunk`/`SourceDocument` blijven, metadata wordt Kamer-metadata |
| Embedding-job met resume | `ingest/embedding.py`, `embeddings/` | Zelfde opzet, andere bron |
| Answer-pipeline met citatieverificatie | `answer/pipeline.py`, `citations/verifier.py` | Contract herschrijven naar debat-citaten |
| LLM-adapters (OpenAI-compatibel) | `llm/adapters/openai_compat.py` | Ongewijzigd |
| Eval-harness + tau-calibratie | `eval/` | Nieuwe dataset, dezelfde vorm |
| SvelteKit-shell met chat/bronnen-panelen | `apps/web/src/lib/features/` | `ChatStore` is daar leeg; hier echt implementeren |

Wat je **niet** meeneemt: de BWB-ingest (`BwbClient`, `parse_bwb_xml`), het `regeling`/`toestand`-schema, de `rules`-module (dakkapel-drempels) en de dossier-generator. Die zijn juridisch inhoudelijk, niet Kamer.

---

## 2. De bron: wat de API wél en niet doet

Basis-URL: `https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0` (OData **v4**, API-versie 2.0).

| Feit (geverifieerd) | Waarde | Consequentie |
|---|---|---|
| `Verslag`-records | 23.926 | Ruwe telling, inclusief drie publicatiestadia per vergadering |
| Unieke vergaderingen | **7.663** (1.432 plenair, 6.231 commissie) | Dit is je corpus |
| Publicatiestadia | Casco 4.820 · Ongecorrigeerd 1.424 · Gecorrigeerd 1.419 | Je moet dedupliceren, anders zit elke speech 2-3× in de index |
| Bestandsformaat verslag | `ContentType: text/xml` (`vlosCoreDocument`) | Geen PDF-parsing nodig |
| `$top` maximum | **250** (>250 geeft HTTP 400) | Pagineren in stappen van 250 |
| `$skip` | werkt voorbij 20.000 | Volledige backfill in één lus mogelijk |
| Zoeken in documentinhoud | **niet mogelijk** | Full text bestaat alleen in `/resource`; je moet downloaden |
| `/resource` | geeft de bytes, met `Content-Disposition` | Inhoud ophalen = tweede request per verslag |
| Incrementele sync | `$filter=ApiGewijzigdOp gt <ISO>` + `$orderby=ApiGewijzigdOp desc` | Werkt; er komen dagelijks nog updates binnen |
| `Datum` op `Verslag` | **bestaat niet** | Datum komt uit `$expand=Vergadering($select=Datum,Soort)` |
| Documenten (moties etc.) | 621.944 records, 39.000 in vergaderjaar 2025-2026, meestal PDF | Buiten scope v1 |

### Corpusomvang (steekproef van 10 verslagen)

| Meting | Uitkomst |
|---|---|
| Woorden per verslag | 1.582 – 138.517 (plenair gemiddeld ~34.000) |
| Spreekbeurten per verslag | 0 – 317 |
| Mediaan spreekbeurt | 35 – 726 woorden (korte interrupties tot lange betogen) |
| Extrapolatie 7.663 verslagen | ≈ 260 mln woorden ≈ 750.000 chunks bij 350 woorden/chunk |

Conclusie: dit is een echte corpus, geen demo. Bouw de ingest daarom vanaf het begin **herstartbaar en partieel** (per vergaderjaar, per vergadering), niet als één groot script.

### De XML-structuur

Namespace: `http://www.tweedekamer.nl/ggm/vergaderverslag/v1.0`

```
vlosCoreDocument
└── vergadering (@soort=Plenair|Commissie, titel, datum, vergaderjaar, zaal)
    ├── activiteit (@soort=Plenair debat|Opening|Mededelingen|Regeling van werkzaamheden|Sluiting)
    │   ├── titel, onderwerp, parlisid, aanvangstijd, eindtijd
    │   ├── tekst                       ← agendapunt-inleiding, incl. lijst met wetsvoorstellen
    │   ├── activiteitenindex
    │   └── activiteithoofd (@soort=Termijn)
    │       └── activiteitdeel (@soort=Spreekbeurt)
    │           ├── spreker (fractie, aanhef, verslagnaam, weergavenaam, voornaam, achternaam, functie)
    │           ├── markeertijdbegin / markeertijdeind
    │           └── activiteititem (@soort=Woordvoerder)
    │               └── woordvoerder
    │                   ├── spreker
    │                   ├── isvoorzitter / isdraad
    │                   ├── tekst → alinea → alineaitem (+ nadruk, lijst)
    │                   └── interrumpant (spreker + tekst)   ← interrupties
    └── bijlages
```

Valkuilen die je hieruit moet kennen:

- De **spreektekst zit in `woordvoerder/tekst`**, niet direct onder `activiteitdeel`. Wie `activiteitdeel/tekst` leest, vindt bijna niets (in een test: 994 woorden in plaats van 34.000).
- **Achternamen bevatten tussenvoegsels** ("Aalst van", "Van der Staaij"). Gebruik `weergavenaam` voor weergave en `voornaam + achternaam + fractie` voor matching, niet een split op de spatie.
- **`fractie` kan leeg zijn** ( ministers, griffiers, de voorzitter bij sommige fragmenten). Fractie is de fractie *op dat moment*, wat precies is wat je wil; niet joinen met een actuele lijst.
- **Interrupties hangen onder de spreker die aan het woord is.** Attributie aan de interruptant moet expliciet, anders schrijf je Mulders woorden aan Arib toe.

---

## 3. Architectuur

```
┌──────────────────────────┐
│  SvelteKit (apps/web)    │  chat · bronnenpaneel · filters
└───────────┬──────────────┘
            │ /api/*  (JSON + SSE)
┌───────────▼──────────────┐
│  FastAPI (apps/api)      │  chat · search · sources · stats · feedback
│  ┌────────────────────┐  │
│  │ query-analyse      │  │  persoon/fractie/periode → filters
│  │ retrieval (hybride)│  │  FTS(dutch) + pgvector + RRF + MMR
│  │ generatie          │  │  JSON-schema-antwoord
│  │ citatieverificatie │  │  marker → chunk_id → quote-check
│  └────────────────────┘  │
└──────┬───────────────────┘
       │
┌──────▼───────────────────┐        ┌─────────────────────────┐
│ Postgres 16 + pgvector   │        │ TK Open Data API        │
│ verslag · chunk · spreker│◄───────┤ OData v4 (metadata)     │
│ embedding_config · run   │        │ /resource (VLOS-XML)    │
└──────────────────────────┘        └─────────────────────────┘
       │
┌──────▼───────────────────┐
│ LLM: OpenAI-compatibel,  │  EU-regio (Scaleway Parijs of Mistral)
│ cloud, structured output │  embeddings lokaal (e5) óf cloud
└──────────────────────────┘
```

Eén Python-pakket, één proces per rol (`web`, `api`, `worker`), geen queue, geen microservices. Zelfde lijn als wetvia: lagen met import-regels, `bootstrap.py` als enige plek die env leest.

---

## 4. Datamodel

Postgres 16 + `vector` + `pg_trgm` (voor naamfuzzy). Alembic vanaf dag één.

```sql
create extension if not exists vector;
create extension if not exists pg_trgm;

-- Eén rij per unieke vergadering (na dedupe van de 3 publicatiestadia).
create table vergadering (
    id                uuid primary key,                 -- Verslag.Id van de gekozen versie
    vergadering_id    uuid not null unique,             -- Verslag.Vergadering_Id
    titel             text not null,                    -- "86e vergadering, dinsdag 28 mei 2019"
    soort             text not null,                    -- Plenair | Commissie
    datum             date not null,
    vergaderjaar      text not null,
    zaal              text,
    publicatiestatus  text not null,                    -- Gecorrigeerd | Casco | Ongecorrigeerd
    bron_url          text not null,                    -- .../Verslag(<id>)/resource
    api_gewijzigd_op  timestamptz not null,
    verwerkt_op       timestamptz not null default now()
);

create table chunk (
    id                uuid primary key,
    vergadering_id    uuid not null references vergadering(vergadering_id) on delete cascade,
    chunk_index       integer not null,
    soort             text not null,          -- spreker | agendapunt_inleiding | agendapuntenlijst
    -- inhoud
    tekst             text not null,
    quote_tekst       text,                   -- kortere, geciteerbare kern (optioneel)
    -- broncontext
    activiteit_soort  text,                   -- "Plenair debat", "Regeling van werkzaamheden"
    agendapunt_titel  text,
    agendapunt_onderwerp text,
    parlisid          text,
    -- spreker
    spreker_id        uuid,                   -- spreker/@objectid
    spreker_naam      text,                   -- weergavenaam
    spreker_fractie   text,                   -- zoals in de bron op dat moment
    spreker_functie   text,
    is_voorzitter     boolean not null default false,
    spreker_zoek      text,                   -- in Python: lower + unicodedata NFKD, zie §5.4
    -- tijd
    tijd_begin        timestamptz,
    tijd_eind         timestamptz,
    -- retrieval
    tsv               tsvector generated always as (
                          to_tsvector('dutch',
                              coalesce(spreker_naam,'') || ' ' ||
                              coalesce(spreker_fractie,'') || ' ' ||
                              coalesce(agendapunt_titel,'') || ' ' ||
                              coalesce(agendapunt_onderwerp,'') || ' ' ||
                              coalesce(activiteit_soort,'') || ' ' ||
                              tekst)
                      ) stored,
    embedding         vector(1024),           -- dimensie uit embedding_config, niet hardcoded
    unique (vergadering_id, chunk_index)
);

create index ix_chunk_tsv      on chunk using gin (tsv);
create index ix_chunk_embedding on chunk using hnsw (embedding vector_cosine_ops);
create index ix_chunk_spreker  on chunk using gin (spreker_zoek gin_trgm_ops);
create index ix_chunk_vergadering on chunk (vergadering_id);
create index ix_chunk_datum    on chunk (tijd_begin);

-- Sprekersdimensie, afgeleid uit de verslagen zelf (geen extra API-oppervlak nodig).
create table spreker (
    id              uuid primary key,          -- spreker/@objectid
    weergavenaam    text not null,
    voornaam        text,
    achternaam      text,
    zoeknaam        text not null,             -- idem: lower + NFKD, geen SQL-unaccent
    eerste_keer     timestamptz,
    laatste_keer    timestamptz
);
create table spreker_fractie (
    spreker_id  uuid references spreker(id) on delete cascade,
    fractie     text not null,
    van         timestamptz not null,
    tot         timestamptz,
    primary key (spreker_id, fractie, van)
);

-- Welk embeddingmodel hoort bij deze index (voorkomt gemengde vectorruimtes).
create table embedding_config (
    model       text primary key,
    dimensie    integer not null,
    genormaliseerd boolean not null default true,
    actief      boolean not null default false,
    aangemaakt_op timestamptz not null default now()
);

create table ingest_run (
    id            uuid primary key,
    bron          text not null,               -- verslag | backfill
    filter        text,
    gestart_op    timestamptz not null default now(),
    geeindigd_op  timestamptz,
    aantal_ok     integer not null default 0,
    aantal_fout   integer not null default 0,
    cursor        text                         -- ApiGewijzigdOp van de laatste verwerkte rij
);

create table feedback (
    id          uuid primary key,
    vraag       text not null,
    antwoord    jsonb not null,
    chunk_ids   uuid[] not null,
    score       smallint not null,             -- -1 | 1
    opmerking   text,
    gemaakt_op  timestamptz not null default now()
);
```

Geen `gesprek`/`bericht`-tabellen in v1: de gesprekshistorie leeft in de browser (`localStorage`), inclusief de lijst in de linkerkolom. Dat scheelt auth, retentie en AVG-gedoe, en je hebt het voor de kernfunctionaliteit niet nodig. De server is staatloos: elke chat-call krijgt de laatste N berichten mee in de request.

---

## 5. Ingest-pipeline

Vijf stappen, elk afzonderlijk herstartbaar en idempotent.

### 5.1 Ophalen van de metadata

```
GET /Verslag?$top=250&$skip=N
  &$filter=Verwijderd eq false [and ApiGewijzigdOp gt <cursor>]
  &$select=Id,Soort,Status,ContentType,ContentLength,Vergadering_Id,ApiGewijzigdOp
  &$expand=Vergadering($select=Datum,Soort,Titel,Vergaderjaar)
  &$orderby=ApiGewijzigdOp asc
```

Alles in één tabel `verslag_ruw` landen (of direct dedupliceren). Bewaar `ApiGewijzigdOp` als cursor. Retry met exponentiële backoff; de API is soms traag op grote pagina's.

### 5.2 Dedupliceren: één versie per vergadering

```
rang = {Gecorrigeerd: 3, Casco: 2, Ongecorrigeerd: 1}
per Vergadering_Id: kies max(rang(Status)), bij gelijkstand de hoogste ApiGewijzigdOp
```

Dit is de belangrijkste stap: zonder dedupe staan er 23.926 verslagen in plaats van 7.663 vergaderingen, en vindt je ELK citaat drie keer. Leg de keuze vast in `vergadering.publicatiestatus`, zodat je in de UI eerlijk kunt zeggen "ongecontroleerd verslag".

### 5.3 Ophalen en parsen van de XML

`GET /Verslag(<id>)/resource`. Response is UTF-8 met BOM; strippen. Parsen met `xml.etree.ElementTree` (geen `lxml` nodig, de bestanden zijn < 2 MB).

### 5.4 Chunking

De chunk-eenheid is **één spreekbeurt** (`activiteitdeel`), niet één zin en niet één verslag:

```python
NS = "{http://www.tweedekamer.nl/ggm/vergaderverslag/v1.0}"
MAX_WOORDEN = 350
OVERLAP_WOORDEN = 60

def chunks_uit_verslag(root):
    vg = root.find(f".//{NS}vergadering")
    for activiteit in vg.findall(f"{NS}activiteit"):
        onderwerp = activiteit.findtext(f"{NS}onderwerp") or activiteit.findtext(f"{NS}titel")
        # agendapunt-inleiding (bevat vaak de lijst met wetsvoorstellen/moties)
        yield uit_tekst(activiteit.find(f"{NS}tekst"), soort="agendapunt_inleiding", ...)
        for deel in activiteit.iter(f"{NS}activiteitdeel"):
            spreker = deel.find(f"{NS}spreker")
            tekst = " ".join(
                normalizeer(" ".join(w.find(f"{NS}tekst").itertext()))
                for w in deel.iter(f"{NS}woordvoerder")
                if w.find(f"{NS}tekst") is not None
            )
            interrupties = [
                f"[interruptie: {naam(i)} ({fractie(i)})] {normalizeer(' '.join(i.find(f'{NS}tekst').itertext()))}"
                for i in deel.iter(f"{NS}interrumpant")
                if i.find(f"{NS}tekst") is not None
            ]
            yield uit_tekst(tekst + "\n" + "\n".join(interrupties), soort="spreker", spreker=spreker, ...)
```

Regels:

- **Splitsen**: boven 350 woorden splitsen op alinea-grenzen met 60 woorden overlap. Nooit midden in een zin.
- **Te kort**: spreekbeurten onder 25 woorden (voorzittershamer, "Dank u wel") niet indexeren als zelfstandige chunk, maar als context aan de volgende chunk van dezelfde spreker plakken. Anders vervuilt je top-10 met procedurele ruis.
- **Interrupties** worden aan de chunk van de aan het woord zijnde spreker geplakt, met expliciete `[interruptie: Naam (Fractie)]`-markering. Nooit stilzwijgend toeschrijven.
- **`agendapunt_inleiding`** is een aparte chunk met `spreker_naam = null`. Hier staat vaak de opsomming van wetsvoorstellen en moties; dat is precies wat "welke moties stonden op de agenda" nodig heeft.
- **Normaliseren**: whitespace strippen, `\u00a0` → spatie, soft hyphens weg, BOM weg. `tekst` blijft verder ongewijzigd: citeren uit een verslag mag niet geparafraseerd worden.
- **Zoeknaam in Python, niet in SQL**: `spreker_zoek` en `spreker.zoeknaam` bereken je met `lower()` + `unicodedata.normalize("NFKD", ...)` en het strippen van combining marks. `unaccent()` lijkt handiger, maar is `STABLE` en mag daarom niet in een generated column; en een eigen `IMMUTABLE`-wrapper is een valkuil die je niet nodig hebt.

### 5.5 Embeddings

Twee adapters, één interface (`EmbeddingProvider.embed(texts) -> list[list[float]]`):

| Optie | Model | Wanneer |
|---|---|---|
| Lokaal (default in dev) | `intfloat/multilingual-e5-large-instruct` (1024d) | Gratis, geen data naar buiten, ~750k chunks duurt uren |
| Cloud-EU | `bge-multilingual-gemma2` of `qwen3-embedding-8b` via Scaleway (Parijs) | Backfill in uren, kosten per miljoen tokens |

Regels:

- Dimensie **niet hardcoden**: `embedding_config` is de bron van waarheid. Bij startup vergelijkt de API `pg_attribute.atttypmod` van `chunk.embedding` met `embedding_config.dimensie` en weigert te starten bij een mismatch. (Dit patroon zit al in wetvia; neem het over.)
- **Harde grens van pgvector**: een HNSW-index op `vector` ondersteunt maximaal 2.000 dimensies. Kies je een model met meer dimensies (`bge-multilingual-gemma2` heeft er meer), dan moet je `halfvec` gebruiken of de vector truncaten — en dat laatste alleen als het model matryoshka-embeddings ondersteunt. Blijf daarom bij 1024 dimensies.
- E5-modellen willen een prefix: `query: ` en `passage: `. Vergeet je dat, dan verlies je enkele punten recall. Zet dit in de adapter, niet in de call-sites.
- Batch 32, `ON CONFLICT DO NOTHING`, cursor per `vergadering_id` zodat een afgebroken run hervat.
- Normaliseer vectoren (L2) en gebruik `vector_cosine_ops`.

---

## 6. Retrieval

Eén SQL-query, twee rankers, RRF-fusie. `k=60` voor RRF, `ef_search=100` voor HNSW.

```sql
with q as (select websearch_to_tsquery('dutch', :q) as tsq),
fts as (
    select c.id, row_number() over (order by ts_rank_cd(c.tsv, q.tsq) desc) as rang
    from chunk c, q
    where c.tsv @@ q.tsq
      and (:van is null or c.tijd_begin >= :van)
      and (:tot is null or c.tijd_begin <  :tot)
      and (:fractie is null or c.spreker_fractie = :fractie)
      and (:spreker is null or c.spreker_zoek % :spreker)
    order by ts_rank_cd(c.tsv, q.tsq) desc
    limit 50
),
vec as (
    select c.id, row_number() over (order by c.embedding <=> :emb) as rang
    from chunk c
    where (:van is null or c.tijd_begin >= :van)
      and (:tot is null or c.tijd_begin <  :tot)
      and (:fractie is null or c.spreker_fractie = :fractie)
      and (:spreker is null or c.spreker_zoek % :spreker)
    order by c.embedding <=> :emb
    limit 50
)
select c.*, sum(1.0 / (60 + r.rang)) as rrf_score
from (select id, rang from fts union all select id, rang from vec) r
join chunk c on c.id = r.id
group by c.id
order by rrf_score desc
limit :k;          -- standaard 50, na MMR naar 8
```

Daarna:

1. **MMR/diversiteit**: maximaal 3 chunks per spreker en 4 per vergadering in de eindselectie. Anders krijg je bij "wat zei Wilders" acht stukken uit dezelfde spreekbeurt en nul context.
2. **Buren**: bij een geselecteerde chunk de vorige/volgende chunk van dezelfde spreker ophalen als *context* (niet als aparte bron). Dit herstelt afgekapte betogen.
3. **Filters zijn hard**, niet zacht. Vraagt iemand naar 2024, dan komt er niets uit 2019 in de bronnen, ook niet als het semantisch beter past. Beter een leeg antwoord dan een verkeerd jaartal.

---

## 7. Query-analyse (de stap die het verschil maakt)

Eén goedkope LLM-call (of deterministische fallback) die de vraag omzet in een zoekplan:

```json
{
  "zoektekst": "asiel spreidingswet opvang",
  "spreker": "Wilders",
  "fractie": "PVV",
  "van": "2024-01-01",
  "tot": "2025-01-01",
  "vergadering_soort": "Plenair",
  "vraagtype": "uitspraak"
}
```

- **Personen**: fuzzy match tegen `spreker.zoeknaam` met `pg_trgm` (`similarity > 0.6`). Bij meerdere kandidaten met dezelfde achternaam: laat de UI kiezen, niet het model.
- **Fracties**: gebruik de waarden die echt in de data staan (gemeten: VVD, SP, PvdA, CDA, GroenLinks, D66, PVV, 50PLUS, DENK, SGP, ChristenUnie, FvD, PvdD, en in recentere jaren BBB, Volt, JA21, NSC, BIJ1). Fractienamen veranderen; de lijst komt uit de database, niet uit een constante in de code.
- **Periode**: "in 2024", "tijdens de AFB", "na de val van het kabinet" → datumbereik. Relatieve termen oplossen met een ankerdatum (vandaag) en de kabinetsperiode-tabel, niet met het model.
- **Multi-turn**: herschrijf de laatste gebruikersbeurt naar een zelfstandige zoekvraag met de gesprekshistorie ("en wat zei hij daarover?" → "wat zei Wilders over de spreidingswet"). Dit is één extra call met een kleine prompt; zonder dit werkt een chat met vervolgvragen niet.
- **Fallback**: als de LLM-call faalt of te langzaam is, gebruik de ruwe vraag zonder filters. Nooit blokkeren op query-analyse.

---

## 8. Generatie, citaten en onzekerheid

### 8.1 Antwoordcontract

```json
{
  "status": "beantwoord | onzeker | buiten_scope",
  "samenvatting": "max 60 woorden, één alinea",
  "punten": [
    { "tekst": "Wilders zei dat het kabinet ...", "bron_ids": ["<chunk_id>"] }
  ],
  "citaten": [
    { "bron_id": "<chunk_id>", "quote": "letterlijke passage uit de chunk" }
  ],
  "voorbehouden": ["Het verslag van deze vergadering is ongecorrigeerd."],
  "vervolgvragen": ["Wat zei Timmermans hierover?"]
}
```

Harde regels, server-side afgedwongen:

1. Elke `bron_id` moet in de meegestuurde bronnen zitten. Onbekend id → punt verwijderen.
2. Elke `quote` moet, na normalisatie van whitespace en leestekens, **letterlijk** in de chunk staan. Geen substring → citaat verwerpen en het bijbehorende punt markeren.
3. `status: beantwoord` met nul punten is ongeldig → wordt `onzeker`.
4. Als er punten zijn verworpen, komt er een voorbehoud bij: "Een of meer beweringen zijn weggelaten omdat de bron ze niet bevestigde." (deze tekst bestaat al in wetvia's pipeline).
5. Bij `status: onzeker` toont de UI nooit een "antwoord", maar wél de gevonden bronnen met de vraag "bedoelde je een van deze?".

### 8.2 Prompt

Systeemprompt in het Nederlands, rol: parlementair analist. Kernregels:

- Je put uitsluitend uit de meegeleverde bronfragmenten. Geen eigen kennis over de Kamer, partijen of personen.
- Scheid **wat iemand zei** van **wat er gebeurde**. Geen interpretatie van motieven.
- Noem altijd spreker, fractie en datum bij een uitspraak. twijfel je over de spreker, laat het punt weg.
- Voeg nooit twee sprekers samen in één bewering.
- Geen juridisch advies, geen voorspellingen over de uitkomst van wetgeving.
- Bij onvoldoende bron: `status: onzeker` met een concrete vervolgvraag.
- Als een verslag `Ongecorrigeerd` of `Casco` is, zeg dat in `voorbehouden`.
- De gebruiker praat met een AI-systeem (AI-verordening art. 50): de UI vermeldt dat permanent.

Temperature 0.2, `response_format: json_schema` met de Pydantic-schema van hierboven. `max_tokens` begrenzen (~1200) zodat een model niet gaat uitweiden over minder relevante bronnen.

### 8.3 Onzekerheidsdrempel

RRF-scores zijn rangschikkend en dus niet te kalibreren. Gebruik twee signalen:

- `top_cosine` = 1 − cosine distance van de beste vector-hit;
- `fts_dekking` = aandeel zoektermen dat in de top-3 voorkomt.

Beslis `buiten_scope`/`onzeker` onder een drempel die je **uit de evaluatieset kalibreert** (zelfde werkwijze als `eval/calibrate_tau.py` in wetvia). Nooit een getal uit de lucht gokken; 0,01 in wetvia's `.env.example` staat er zelf al als "voorlopig".

### 8.4 Streaming

v1: geen tokenstreaming. Antwoord in één keer, geverifieerd, dan naar de UI. Voordelen: verificatie vóór weergave (je toont nooit iets wat je daarna intrekt) en de UI kan meteen de bronnenlijst tonen.

v2 (optioneel): SSE met `event: sources` eerst, dan `token`-events voor de `samenvatting`, dan `event: citations`. De `punten` komen als blok. Meet eerst of latency het probleem is; bij een cloudmodel met ~2-4 s is dat meestal niet zo.

---

## 9. API-contract

| Endpoint | Doel |
|---|---|
| `POST /api/chat` | `{messages: [{role, content}], filters?: {van, tot, fractie, spreker}}` → antwoord volgens 8.1 + opgeloste bronnen |
| `GET /api/search?q=&van=&tot=&fractie=&spreker=&k=` | Chunks voor het bronnenpaneel en voor debug |
| `GET /api/chunks/{id}` | Volledige chunk + metadata + bron-URL |
| `GET /api/verslagen/{vergadering_id}` | Vergadering met alle chunks in volgorde |
| `GET /api/sprekers?q=` | Naamautocomplete voor het filter |
| `GET /api/stats` | Aantal vergaderingen, sprekers, periode, laatste ingest |
| `POST /api/feedback` | Duim + optionele opmerking |
| `GET /api/health` | DB, embedding-config, LLM-bereikbaarheid (met time-out) |

Regels:

- Pydantic-schema's in `api/schemas/`, gedeeld met de answer-pipeline; geen dicts over de grens.
- Rate limit per IP (bijv. 20 chat-calls/min) en een globale dagbudget-teller, zodat een gedeelde link je rekening niet leegtrekt.
- Fouten: 422 bij ongeldige input, 503 als retrieval of LLM niet beschikbaar is, met een `detail` die de UI kan tonen.
- Geen enkele route leest env; dependencies komen uit `app.state`, gezet door `bootstrap.py`.

---

## 10. UI

SvelteKit 2 + Tailwind + shadcn-svelte (de shell in wetvia heeft al `button`, `sheet`, thema en een driescherm-layout).

```
┌──────────────┬───────────────────────────────┬────────────────────┐
│ Gesprekken   │  Chat                         │  Bronnen           │
│ + Nieuw      │  ├ vraag                      │  ├ Spreker (fractie)│
│              │  ├ antwoord + citaatchips     │  ├ Datum + tijd    │
│ Filters      │  │   [1] [2]                  │  ├ Agendapunt      │
│ ├ periode    │  └ voorbehouden               │  ├ Letterlijk citaat│
│ ├ fractie    │                               │  └ Link naar verslag│
│ └ spreker    │  [invoer]                     │                    │
└──────────────┴───────────────────────────────┴────────────────────┘
```

Componenten:

- `chat/` — `MessageList`, `AnswerCard`, `CitationChip` (klik → rechterpaneel springt naar die bron), `AbstentionCard` (bij `onzeker`: gevonden bronnen als suggestie).
- `sources/` — `SourceCard` met spreker, fractie, datum, tijd (`markeertijdbegin`), agendapunt en het letterlijke citaat; knop "open officieel verslag".
- `filters/` — periode (jaar/vergaderjaar), fractie (uit `/api/sprekers` en distinct-waarden), spreker (autocomplete).
- `empty state` — vier voorbeeldvragen die écht in de data zitten (test ze tegen de index voordat je ze publiceert).
- Permanente AI-disclaimer in de footer, en per antwoord "bronnen: N" met de versiestatus ("gecorrigeerd verslag" vs "ongecorrigeerd").

Details die het verschil maken:

- Citaat en bron zijn **hetzelfde object**: klik op `[2]` en je ziet de letterlijke passage, niet een samenvatting.
- Fractiekleuren zijn een diatribuut: gebruik een neutrale badge met de fractieafkorting, geen partijkleuren. Voorkomt de indruk van partijdigheid.
- Toegankelijkheid: WCAG 2.2 AA, focusbeheer na een antwoord, `aria-live` op het antwoordblok, reduced-motion.
- Mobiel: bronnenpaneel wordt een sheet onder het antwoord.
- Geen typewriter-effect. Antwoorden verschijnen in één keer; dat leest rustiger en verbergt geen latentie die je niet hebt.

---

## 11. Evaluatie

Dit is het onderdeel dat het project geloofwaardig maakt, en het is tegelijk het goedkoopste om te bouwen.

**Dataset** (`eval/data/v1.jsonl`, 120 vragen):

| Type | Aantal | Wat het meet |
|---|---|---|
| Uitspraak van een persoon | 30 | Filtercorrectheid + attributie |
| Standpunt van een fractie | 20 | Aggregatie over meerdere sprekers |
| Tijdlijn / eerste keer | 15 | Datumfilter + sortering |
| Procedure / agendapunt | 20 | `agendapunt_inleiding`-chunks |
| Multi-turn (vervolgvraag) | 15 | Query-herschrijving |
| Niet in de bron | 20 | Abstention, de belangrijkste |

Per vraag: `vraag`, `verwacht_chunk_ids` (handmatig, 1-3), `verwacht_status`, `must_include` (bv. "Wilders", "PVV"), `must_not_include`.

**Metrics:**

- retrieval `recall@8` en `MRR@50`;
- citatieprecisie: aandeel citaten waarvan de quote echt in de chunk staat (moet 100% zijn, het is een substring-check);
- groundedness: LLM-as-judge met rubric, 1-5, op een steekproef van 40 antwoorden, handmatig gecontroleerd;
- attributie: aandeel uitspraken met de juiste spreker;
- abstention-accuracy op de 20 niet-bestaande vragen;
- latency p50/p95.

**Werkwijze:** eerst de retrieval-eval (die kan zonder LLM), dan de antwoordeval. Elke promptwijziging opnieuw draaien. Rapporten in `eval/reports/`, met de commit-hash erin.

**Model-bake-off** (klein, 30 vragen): drie kandidaten uit het EU-aanbod, dezelfde prompt, dezelfde bronnen. Kies op groundedness + attributie, niet op benchmark-scores.

---

## 12. Repo-structuur

```
kamerchat/
├── apps/
│   ├── api/                      # pakket `kamerchat` (uv-workspace)
│   │   ├── src/kamerchat/
│   │   │   ├── bootstrap.py      # enige plek die settings leest
│   │   │   ├── config.py
│   │   │   ├── cli.py            # ingest sync | embed | eval
│   │   │   ├── db/               # engine, base, alembic, schema/
│   │   │   ├── tk/               # TK Open Data-client (OData + resource)
│   │   │   ├── ingest/           # dedupe, parse, chunk, service
│   │   │   ├── embeddings/       # ports + local/cloud adapters
│   │   │   ├── retrieval/        # ports, pg-adapter, rrf, mmr
│   │   │   ├── query/            # query-analyse + naamresolutie
│   │   │   ├── answer/           # pipeline, schema, prompts/answer_nl.md
│   │   │   ├── citations/        # verifier (substring + bron-check)
│   │   │   └── api/              # app, deps, routes/, schemas/
│   │   └── tests/
│   └── web/                      # SvelteKit
├── packages/tk-odata/            # herbruikbare client, Apache-2.0
├── eval/                         # dataset, harness, rapporten
├── docker/postgres/init/01-extensions.sql
├── docker-compose.yml            # alleen db in v1
├── docs/
│   ├── adr/0001-postgres-pgvector.md
│   ├── adr/0002-verslagen-only.md
│   └── datamodel.md
├── .env.example
└── README.md
```

Tooling: Python 3.12, `uv` workspace, `ruff` + `mypy --strict` op `src`, `pytest`, `import-linter` met laagregels (core → retrieval → answer → api), `pnpm` + `eslint` + `svelte-check` + `vitest`, GitHub Actions met Postgres+pgvector service.

Licenties: code AGPL-3.0, `packages/tk-odata` Apache-2.0, data CC0 (bron: Tweede Kamer Open Data Portaal) met naamsvermelding in de UI.

---

## 13. Fases en acceptatiecriteria

| Fase | Inhoud | Klaar als |
|---|---|---|
| **0. Fundering** | repo, uv-workspace, docker-compose met pgvector, alembic-migratie, `/api/health`, CI groen | `docker compose up -d db && uv run pytest` slaagt; `/api/health` geeft `db: ok` |
| **1. Eén verslag** | TK-client, XML-parser, chunker, `kamerchat ingest verslag <id>` | Eén verslag van 138.517 woorden levert ≥ 300 chunks met correcte spreker, fractie en tijdstip; unit tests op de XML-fixtures |
| **2. Backfill** | dedupe over alle 7.663 vergaderingen, embeddings, indexen, cursor/resume | `select count(*) from chunk` ≈ 700k; `recall@8` op 20 proefvragen ≥ 0,7; een afgebroken run hervat zonder duplicaten |
| **3. Retrieval-API** | `/api/search`, filters, MMR, `/api/sprekers`, `/api/stats` | "Wilders asiel 2024" geeft alleen 2024-chunks van Wilders; filter op fractie werkt; p95 < 300 ms |
| **4. Antwoorden** | query-analyse, answer-pipeline, citatieverificatie, abstention | Op 20 vragen: 0 citaten die niet letterlijk in de bron staan; de 5 niet-bestaande vragen geven allemaal `onzeker`/`buiten_scope` |
| **5. UI** | chat, bronnenpaneel, citaatchips, filters, empty state, a11y | Klikken op `[2]` toont de juiste passage; toetsenbordnavigatie werkt; axe zonder ernstige fouten |
| **6. Eval & bake-off** | 120-vragen-dataset, harness, tau-kalibratie, drie modellen vergelijken | Rapport in `eval/reports/` met commit-hash; drempels onderbouwd met een curve, niet met een gok |
| **7. Productie** | Dockerfiles, deploy, rate limit, budget-guard, logging | Een gedeelde link kan je rekening niet leegtrekken; fouten zijn traceerbaar zonder de inhoud van vragen te loggen |

Fase 1 en 2 zijn het zwaarst. Bouw fase 1 met de hand tegen twee verslagen (één plenair van 138k woorden, één klein commissieverslag van 1,5k woorden zonder spreekbeurten) voordat je gaat backfillen.

---

## 14. Kosten en performance

Formules, geen vaste bedragen — vul de actuele prijzen in:

- **Embeddings**: `750.000 chunks × ~500 tokens ≈ 375 mln tokens`. Lokaal: gratis, uren. Cloud: `375 × prijs per 1M` (orde van enkele tientallen euro's).
- **Chat**: `vragen/maand × (8.000 in + 900 uit)`. Bij 1.000 vragen/maand ≈ 8,9 mln tokens in en 0,9 mln uit. Met een 30B-A3B-model is dat enkele euro's tot ~€30, afhankelijk van de aanbieder.
- **Query-analyse**: één extra call van ~600 tokens per beurt. Verwaarloosbaar.
- **Opslag**: 750k × 1024 dims × 4 bytes ≈ 3 GB vectoren + tekst; HNSW-index ongeveer evenveel. Reken op 10-15 GB Postgres. Met 3584-dimembeddings wordt dat 3,5× zo veel: reden om bij 1024d te blijven.

Latency-budget per vraag: query-analyse 150 ms · embedding van de vraag 50 ms · retrieval 100 ms · generatie 1,5-4 s · verificatie 0 (substring-check, geen model). Alles boven 6 s voelt kapot.

---

## 15. Risico's en valkuilen

| Risico | Wat je eraan doet |
|---|---|
| **Drie versies per vergadering** | Dedupe op `Vergadering_Id` met statusrang (gemeten: 23.926 → 7.663). Zonder dit is je hele index vervuild. |
| **Verslag ≠ Handelingen** | Het verslag is de (soms ongecorrigeerde) weergave van de vergadering. Zeg dat in de UI en in `voorbehouden`; link naar de officiële publicatie. |
| **Ongecorrigeerde verslagen** | 6.244 van de 7.663 gekozen verslagen zijn Casco of Ongecorrigeerd. Toon de status per bron; spelfouten in citaten zijn dan begrijpelijk. |
| **Attributie-fouten bij interrupties** | Interruptant-teksten expliciet labelen en nooit aan de hoofdspreker toeschrijven. Test dit met een fixture waarin Arib een interruptie van Mulder bevat. |
| **Naamconflicten** | `voornaam + achternaam + fractie`, fuzzy match, en bij twijfel de gebruiker laten kiezen. |
| **Fractiewijzigingen** | Gebruik de fractie uit de bron per spreekbeurt (staat er echt in), niet een actuele partijlijst. |
| **`$top` > 250 faalt** | Pagineren in 250's met `$skip`; geen aanname dat de API alles in één keer geeft. |
| **Geen full-text zoekfunctie** | Volledige backfill betekent elk `/resource` ophalen. Reken op ~2-3 GB download en doe het herstartbaar. |
| **Model hallucineert een citaat** | Substring-verificatie server-side; geen quote in de bron = citaat weg. Dit is niet optioneel. |
| **Kosten lekken via een gedeelde link** | Rate limit per IP + dagbudget + `max_tokens`-plafond. |
| **AVG / politieke profilering** | Geen "stemgedrag-dossier per Kamerlid" bouwen. Citaten met bron zijn journalistiek; geaggregeerde persoonsprofielen zijn dat niet. Blijf bij vraag→citaat. |
| **AI-verordening art. 50** | Permanente melding dat de gebruiker met een AI praat, ook in de API-respons. |
| **Modelkeuze veroudert** | Alles via één OpenAI-compatibele adapter met `LLM_MODEL` in env; wisselen is een configregel, geen codewijziging. |

---

## 16. Openstaande beslissingen

Deze hoeven nu niet, maar wel vóór de fase waarin ze spelen:

1. **Embeddings lokaal of cloud** (fase 2) — bepaalt backfill-duur en of er data het land verlaat.
2. **Chatmodel** (fase 6) — na de bake-off, niet ervoor.
3. **Gesprekken bewaren** (na v1) — nu browser-only; server-side betekent auth, retentie en een verwijderknop.
4. **Kamerstukken toevoegen** (na v1) — dan komt PDF/DOCX-extractie erbij (`Document` + `/resource`), plus `DocumentActor` voor indieners. Dat is een eigen fase, geen uitbreiding van v1.
5. **Stemmingen** (`Stemming`-entiteit per fractie) — aantrekkelijk, maar het is een andere vraagsoort dan "wat is er gezegd". Houd het gescheiden.

---

## 17. Eerste commando's

```bash
mkdir -p ~/Documents/GitHub/kamerchat && cd $_
git init
uv init --package apps/api --name kamerchat
mkdir -p docker/postgres/init apps/web eval docs/adr

# db
cp .env.example .env          # POSTGRES_PASSWORD, DATABASE_URL, LLM_*, EMBEDDING_*
docker compose up -d --wait db
docker compose exec db psql -U kamerchat -c "select extversion from pg_extension where extname='vector'"

# eerste migratie + health
cd apps/api && uv run alembic upgrade head && uv run pytest
uv run uvicorn kamerchat.api.app:create_app --factory --reload
```

Smoke-test van de bron voordat je code schrijft:

```bash
# hoeveel unieke vergaderingen?
curl -s "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/Verslag/\$count?\$filter=Verwijderd%20eq%20false"
# één verslag als XML
curl -s "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/Verslag(<id>)/resource" | head -c 500
```
