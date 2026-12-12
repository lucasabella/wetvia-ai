# Wetvia

**Wat zei de Tweede Kamer?** Vraag Kamerchat naar een uitspraak en lees het citaat in het officiële verslag. In het huurdossier zie je hoe je een Kamerdebat naast de uiteindelijke wettekst legt.

[Bekijk de rondleiding](docs/media/walkthrough.mp4) · [Engineering case study in English](docs/portfolio.md) · [Officiële bronnen](apps/web/src/lib/dossier/publications.json)

![Wetvia met de Amsterdamse grachten en een uitleg over Kamerchat](docs/media/home.webp)

## Probeer Wetvia

Met Node 22.12+ en pnpm 10, vanuit de projectmap

```bash
pnpm install --frozen-lockfile
pnpm --dir kamerchat/apps/web install --frozen-lockfile
pnpm --filter @wetvia/web dev
```

Open de lokale URL die Vite toont. Voor de demo heb je geen account, database of modelsleutel nodig.

### Stel een vraag

Klik op **Stel een vraag**. Probeer *Wat zei Beckerman over de huurverhoging?* en klik op [1] bij het antwoord. Je ziet de spreker, fractie, datum, tijd en een link naar het officiële verslag. Sluit de bron en kies via **Filters** een andere fractie. Stel de vraag opnieuw om te zien wat het filter uitsluit. Met Ctrl+K of ⌘K zoek je een eerder gesprek op titel.

![Kamerchat met het vraagveld en drie voorbeeldvragen](docs/media/kamerchat-start.webp)

De demo zoekt per vraag op woorden in 18 fragmenten uit [twee vergaderverslagen](kamerchat/apps/api/tests/fixtures/README.md). Gesprekken en beoordelingen blijven in je browser. Met `python scripts/kamerchat_sample.py` maak je de selectie opnieuw uit de XML-bestanden.

De [Kamerchat-interface](kamerchat/apps/web/src/lib/Kamerchat.svelte) is dezelfde als in de zelfstandige app. Voor antwoorden van de Kamerchat-server stel je bij het bouwen de publieke basis-URL in, bijvoorbeeld `VITE_KAMERCHAT_API_BASE=http://127.0.0.1:8000 pnpm --filter @wetvia/web dev`. De server moet de webapp via CORS toelaten. De zelfstandige app gebruikt nog steeds `PUBLIC_API_BASE`.

### Huurdossier 36 195

Kies in de zijbalk **Terug naar Wetvia** en open **Huurdossier**.

1. Kies **Mag ik nog een tijdelijk huurcontract krijgen?** Klik op een nummer om de bijbehorende passage en de officiële publicatie te bekijken.
2. Open **Tijdlijn** en kies **Overgangsrecht**. De datum waarop het contract is gesloten maakt verschil.
3. Zoek op **studenten**. Vergelijk letterlijk zoeken met zoeken op woordvarianten. Probeer daarna **dakkapel**.
4. Open **Benchmark** en verhoog de drempel voor MiniLM. Klik op een vraag om de gevonden passages en eventuele missers te zien.

Het dossier bevat vijf vooraf geschreven antwoorden en achttien controleerbare passages uit vijf publicaties. De tijdlijn beschrijft de wetswijziging per 1 juli 2024. Het is een historische selectie. Vrij zoeken rangschikt passages in de browser. De optionele AI-functie hieronder werkt op een afzonderlijke wettenbank.

## Wat leverde vectorzoeken op?

In deze kleine ontwikkelset vond BM25 met woordvarianten alle veertien doelpassages in de top drie. MiniLM toevoegen leverde bij de gekozen drempel twee onterechte resultaten op. Daarom gebruikt de vrije zoekfunctie in het dossier standaard BM25 met woordvarianten.

| Methode | Doel in top 3 | MRR | Terecht geen resultaat |
|---|---:|---:|---:|
| BM25 | 10/14 | 0,68 | 4/4 |
| BM25 met woordvarianten | 14/14 | 0,96 | 4/4 |
| MiniLM | 6/14 | 0,36 | 2/4 |
| BM25 met woordvarianten + MiniLM via RRF | 14/14 | 0,96 | 2/4 |

De cosinusdrempel is 0,40. Deze [ontwikkelvragen](apps/web/src/lib/dossier/cases.json) hielpen bij het ontwerpen van de zoekfunctie. De resultaten meten geen juridische juistheid en gelden niet voor de volledige BWB-index. De [casestudy](docs/portfolio.md) beschrijft de methode, een misser en de stappen om de scores te reproduceren.

## API voor de wettenbank

`POST /api/chat` haalt op de gevraagde peildatum maximaal acht passages op. Een taalmodel selecteert citaten. De server controleert of elk citaat letterlijk uit de opgegeven passage in de prompt komt. Bij één ongeldig citaat houdt de server de hele selectie achter. De controle kan niet vaststellen of de selectie volledig of juridisch relevant is. Voor de zoekdrempel `ANSWER_ABSTENTION_TAU` ontbreekt nog een onafhankelijke kalibratieset. Standaard staat de drempel op nul.

```mermaid
flowchart LR
  B[BWB / SRU] --> I[Ingest en embeddings]
  I --> P[(PostgreSQL + pgvector)]
  W[SvelteKit · lokale AI-modus] --> A[FastAPI]
  A --> R[Peildatum en hybride zoekactie]
  R --> P
  R --> M[Ollama of OpenAI-compatibel model]
  M --> V[Controle van bronnummer en citaat]
  V --> O[Passages of onzeker]
```

Voor lokaal gebruik met een draaiende Ollama-server en het in `.env` ingestelde model

```bash
cp -n .env.example .env
docker compose up -d --wait db
uv sync --all-packages --all-groups --extra embeddings
(cd apps/api && uv run --env-file ../../.env --no-sync alembic upgrade head)
uv run --no-sync wetvia ingest bwb --ids BWBR0005290
uv run --no-sync wetvia embed
uv run --no-sync uvicorn wetvia.bootstrap:app --port 8008
```

Open in een tweede terminal de webapp met `VITE_LOCAL_CHAT=true pnpm --filter @wetvia/web dev`. Kies in het **Huurdossier** voor **Zoek met AI in de wettenbank**. De Vite-proxy werkt alleen tijdens ontwikkeling. De ingest haalt de huidige en eventueel eerstvolgende versie op. Een historische peildatum werkt alleen als die versie in de database staat. Zie [API-documentatie](apps/api/README.md) voor de overige zoekroutes en het hervatten van embeddings.

[Kamerchat](kamerchat/PLAN.md) heeft een eigen API voor Tweede Kamer-debatten, met een eigen uv-workspace en lockfile in `kamerchat/`. De samenvoeging van de implementaties staat in [#100](https://github.com/lucasabella/wetvia-ai/issues/100). De Eerste Kamer-passage in het huurcontractendossier is afkomstig uit het [officiële verslag van 7 november 2023](https://www.eerstekamer.nl/verslagdeel/20231107/wet_vaste_huurcontracten_2).

## Documentatie

| # | Document | Inhoud |
|---|---|---|
| 01 | [Kritische beoordeling](docs/01-kritische-beoordeling.md) | Risico's, concurrenten, juridisch kader |
| 02 | [AI-architectuur](docs/02-ai-architectuur.md) | Modelkeuze, RAG vs fine-tuning, structured output, evaluatie |
| 03 | [UI/UX](docs/03-ui-ux.md) | Designprincipes, schermen, toegankelijkheid |
| 04 | [Tech stack](docs/04-tech-stack.md) | SvelteKit, FastAPI, Postgres+pgvector, serving, security |
| 05 | [MVP-ontwikkelplan](docs/05-mvp-ontwikkelplan.md) | Planning, fases, risico's |
| 06 | [Architectuur en structuur](docs/06-architectuur-structuur.md) | Repo-structuur en conventies |
| — | [Kamerchat-plan](kamerchat/PLAN.md) | Bronanalyse, API-gedrag en hergebruik van de wetten-kant |

## Disclaimer

Geen juridisch advies en geen vervanging van een advocaat, jurist of de gemeente. Antwoorden kunnen fouten bevatten. Gegenereerde documenten zijn **concepten** die je zelf moet controleren. Aan de uitkomst van een vergunningcheck kun je geen rechten ontlenen — dat geldt zelfs voor de officiële Vergunningcheck ([ABRvS 22 februari 2023, ECLI:NL:RVS:2023:736](https://uitspraken.rechtspraak.nl/details?id=ECLI:NL:RVS:2023:736)). Het bevoegd gezag beslist. Bij gebruik van de gekoppelde taalmodellen praat je met een AI-systeem (AI-verordening, art. 50).

## Licentie

**AGPL-3.0** voor de code ([LICENSE](LICENSE)), **CC BY 4.0** voor `docs/` en `eval/data/` ([LICENSE-docs](LICENSE-docs)), **Apache-2.0** voor herbruikbare losse pakketten zoals `packages/nl-wetten-ingest`.

Waarom AGPL en niet Apache: dit is een webapplicatie. Onder Apache-2.0 mag iemand Wetvia als gesloten SaaS aanbieden zonder iets terug te geven; AGPL verplicht wie een aangepaste versie via een netwerk aanbiedt om de bron te delen. Dat past bij een project op publieke, CC0-gelicentieerde overheidsdata. EUPL-1.2 is een goed alternatief als je overheidsgebruik wilt stimuleren; de keuze is later nog om te zetten zolang je de enige auteur bent.

## Bronnen en naamsvermelding

- Wet- en regelgeving: [wetten.overheid.nl](https://wetten.overheid.nl) / KOOP, Basis Wetten Bestand (CC0 1.0)
- Lokale regelgeving: [lokaleregelgeving.overheid.nl](https://lokaleregelgeving.overheid.nl) / CVDR (CC0 1.0)
- Officiële bekendmakingen: [officielebekendmakingen.nl](https://www.officielebekendmakingen.nl) (CC0 1.0)
- Parlementaire informatie: [Tweede Kamer Open Data Portaal](https://opendata.tweedekamer.nl) (CC0 1.0)
- Omgevingswet: [Digitaal Stelsel Omgevingswet](https://developer.omgevingswet.overheid.nl) (CC BY 4.0, "Bron: DSO-LV")

## Bijdragen

Issues met het label `agent-ready` zijn compleet gespecificeerd met acceptatiecriteria, zodat een coding agent ze zelfstandig kan oppakken. Lees eerst [CONTRIBUTING.md](CONTRIBUTING.md) en `docs/04-tech-stack.md`.

## Tooling

Python 3.12 met uv (`apps/api`, `packages/nl-wetten-ingest`, `eval`) en pnpm (`apps/web`). Lint en types: ruff, mypy, import-linter, eslint, svelte-check.

```bash
cd apps/api
uv run ruff check && uv run ruff format --check
uv run mypy src
uv run pytest
uv run lint-imports
```

`training/` valt buiten de uv-workspace: Torch en Unsloth botsen met de API-dependencies en een workspace deelt één lockfile. Fine-tuning krijgt later een eigen pyproject en venv.

## Modelbenchmark

`eval/bench_models.py` meet via Ollama de tijd tot het eerste token, tokens/s, schema-validiteit en (als `nvidia-smi` beschikbaar is) piek-VRAM. Zonder `eval/data/bench.jsonl` schrijft het script een rapport met `niet gemeten` en downloadt het geen modellen — dat is de huidige stand.

```bash
ollama list
uv run python eval/bench_models.py
```

Methode en tags: [eval/README.md](eval/README.md).

## Docker Compose

`docker compose up` start alleen `db`: Postgres 16 met pgvector (`pgvector/pgvector:pg16`) op `127.0.0.1:5432`. Het wachtwoord komt uit `.env`, niet uit het Compose-bestand. Bij de eerste initialisatie draait `docker/postgres/init/01-vector.sql`.

```bash
docker compose up -d --wait db
docker compose exec db psql -U wetvia -c "select extversion from pg_extension where extname='vector'"
```

`api`, `web` en `worker` staan als build-context in het bestand onder de profielen `api`, `web` en `ingest`. Er is nog geen Dockerfile; die profielen falen bij de build. `ollama` (profiel `gpu-linux`) is optioneel — standaard draait Ollama op de host, en op een Mac altijd.
