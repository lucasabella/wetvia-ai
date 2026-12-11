# Wetvia

> Bronvaste antwoorden op Nederlandse publieke data. Elk antwoord verwijst naar een officiële bron, en het systeem zegt het eerlijk als het iets niet weet.

Deze repo bevat één retrieval- en antwoordmotor, met twee corpora erop:

| Toepassing | Map | Corpus | Voorbeeldvraag |
|---|---|---|---|
| **Wetvia** | `apps/` | BWB: wetten, AMvB's, ministeriële regelingen | "Mag ik een dakkapel plaatsen, en wat moet ik indienen?" |
| **Kamerchat** | `kamerchat/` | Tweede Kamer: plenaire debatten en commissievergaderingen sinds 2013 | "Wat zei Wilders over asiel in het debat van 12 juni 2024?" |

## Wat ze delen, en wat niet

**Gedeeld:** hybride retrieval (full-text + pgvector, gecombineerd met RRF en een exacte boost), citatieverificatie tegen de bronnen die daadwerkelijk zijn meegestuurd, en een abstentiedrempel (`ANSWER_ABSTENTION_TAU`) die per corpus wordt gekalibreerd.

**Verschillend:** de bron, de metadata en het citatiecontract. Wetsartikelen hebben een geldigheidsdatum (`peildatum`) en een stabiele identificatie (`artikel`/`lid`). Kamerstukken hebben een spreker, een fractie en een tijdstip. Precies daarom staat er per corpus een eigen adapter, en niet één generieke.

## Status

Eerlijk: de code werkt, de meting ontbreekt nog. Dat is het enige dat tussen dit en "af" staat.

| | Wetvia (wetten) | Kamerchat |
|---|---|---|
| API | `/health`, `/search`, `/sources/{id}` | `/health`, `/chat`, `/search`, `/sources/{id}`, `/sprekers`, `/stats`, `/feedback` |
| CLI | `ingest bwb`, `ingest sync`, `embed` | `ingest-sync`, `ingest-verslag`, `embed`, `stats` |
| Web-UI | SvelteKit-shell, chatfeature nog leeg | volledig: chat, bronnenpaneel, citatiechips, filters |
| Tests | 104 testbestanden | 91 testbestanden |
| Eval-harness | `eval/run.py retrieval`, tau-kalibratie, modelbenchmark | nog leeg |

De Kamerchat-kant is de completere vertical (werkende chat-API én -UI). De wetten-kant heeft de rijkere citatieverificatie (493 vs. 200 regels) en de eval-harness. **Geen van beide is de trunk:** de vereniging is dat.

### Wat nog ontbreekt

- **Geen gecontroleerde evaluatieset.** `eval/data/` bevat één conceptbestand van 162 agent-gegenereerde items. De tau-kalibratie weigert dat bestand met opzet, want het is geen kwaliteitsmeting. `eval/reports/` is leeg. Zonder set is er geen recall@k en geen gekalibreerde tau — dus ook geen onderbouwd antwoord op "hoe goed is dit?".
- **De gedeelde kern is nog niet uitgetrokken.** De twee apps delen nu code door te kopiëren. Dat staat als checklist in [#100](https://github.com/lucasabella/wetvia-ai/issues/100); per module één PR. Zodra dat klaar is, verhuist de motor naar `packages/core` en blijven er twee dunne corpus-adapters over.

## Architectuur

```
   SvelteKit              FastAPI                    Postgres 16
  ┌──────────┐        ┌────────────────┐          ┌──────────────┐
  │ chat-UI  │───────►│ answer/        │─────────►│ pgvector     │
  │ bronnen  │        │ citations/     │          │ full-text NL │
  │ filters  │        │ retrieval/     │          │ regeling     │
  └──────────┘        └───────┬────────┘          └──────▲───────┘
                              │                          │
                     LLM (OpenAI-compatibel)          ingest/
                     • lokaal: Ollama                 • BWB (SRU)
                     • EU-cloud: Scaleway             • TK Open Data (OData v4)
```

Een antwoord komt alleen tot stand uit opgehaalde stukken. De verificatiestap controleert elk citaat tegen de bronnen die in diezelfde call zijn meegestuurd, zodat een verzonnen artikel of een verkeerd toegeschreven citaat niet door de pijplijn komt. Zakt de beste score onder de drempel, dan volgt een abstentie in plaats van een antwoord.

## Snelstart

```bash
# wetten-app
cp .env.example .env
docker compose up -d db
uv sync --all-packages --all-groups
uv run wetvia ingest bwb
uv run wetvia embed
uv run pytest

# Kamerchat (eigen uv-workspace en lockfile)
cd kamerchat
cp .env.example .env
docker compose up -d db
uv sync
uv run kamerchat ingest-sync
uv run kamerchat embed
uv run pytest
```

`kamerchat/` is bewust nog een eigen workspace met eigen `uv.lock`: het is geen lid van de root-workspace tot de gedeelde kern is uitgetrokken (zie [#100](https://github.com/lucasabella/wetvia-ai/issues/100)). Daarom staat het in `tool.uv.workspace.exclude` en in de ruff-exclude van de root.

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

Geen juridisch advies en geen vervanging van een advocaat, jurist of de gemeente. Antwoorden kunnen fouten bevatten. Gegenereerde documenten zijn **concepten** die je zelf moet controleren. Aan de uitkomst van een vergunningcheck kun je geen rechten ontlenen — dat geldt zelfs voor de officiële Vergunningcheck ([ABRvS 22 februari 2023, ECLI:NL:RVS:2023:736](https://uitspraken.rechtspraak.nl/details?id=ECLI:NL:RVS:2023:736)). Het bevoegd gezag beslist. Je praat met een AI-systeem (AI-verordening, art. 50).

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
