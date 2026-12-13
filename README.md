# Wetvia

> Bronvaste antwoorden op Nederlandse publieke data. Elk antwoord verwijst naar een officiële bron, en het systeem zegt het eerlijk als het iets niet weet.

Deze repo bevat één retrieval- en antwoordmotor, met twee corpora erop:

| Toepassing | Map | Corpus | Voorbeeldvraag |
|---|---|---|---|
| **Wetvia** | `apps/` | BWB: wetten, AMvB's, ministeriële regelingen | "Mag ik een dakkapel plaatsen, en wat moet ik indienen?" |
| **Kamerchat** | `kamerchat/` | Tweede Kamer: plenaire debatten en commissievergaderingen sinds 2013 | "Wat zei Wilders over asiel in het debat van 12 juni 2024?" |

## Wat ze delen, en wat niet

**Gedeeld:** hybride retrieval (full-text + pgvector, gecombineerd met RRF en een exacte boost), citatieverificatie tegen de bronnen die daadwerkelijk zijn meegestuurd, en een abstentiedrempel (`ANSWER_ABSTENTION_TAU`) die per corpus wordt gekalibreerd.

**Verschillend:** de bron, de metadata en het citatiecontract. Wetsartikelen hebben een geldigheidsdatum (`peildatum`) en een stabiele identificatie (`artikel`/`lid`). Debatfragmenten hebben een spreker, een fractie en een tijdstip. Precies daarom staat er per corpus een eigen adapter, en niet één generieke.

## Status

Wetvia zoekt in de lokaal geïmporteerde landelijke regelgeving. De API controleert modelcitaten tegen de meegestuurde passages. Voor [vergunningen en Kamerwerk](docs/08-vergunningen-en-kamer.md) zijn er ook stappenplannen, een documentcheck, optionele lokale indexen van verordeningen en loketpagina's en een online overzicht van ontvangen wetsvoorstellen. Een onafhankelijke meting van de antwoordkwaliteit ontbreekt nog.

| | Wetvia (wetten) | Kamerchat |
|---|---|---|
| Corpus | 61 kernregelingen plus 14 aanvullende regelingen | TK-verslagen; lokaal nog niet geïngest |
| API | `/api/health`, `/api/chat` (SSE), `/api/search`, `/api/sources/{id}` | `/health`, `/chat`, `/search`, `/sources/{id}`, `/sprekers`, `/stats`, `/feedback` |
| CLI | `ingest bwb --preset mvp\|kern\|bestuur`, `ingest sync`, `embed` | `ingest-sync`, `ingest-verslag`, `embed`, `stats` |
| Web-UI | chat, bronnenpaneel, citatiechips, geschiedenis, lokaal/cloud met toestemming | chat, bronnenpaneel, citatiechips, filters |
| LLM | Ollama (lokaal) of een vast EU-endpoint: Scaleway of Mistral AI | OpenAI-compatibel |
| In CI | ja | nee |

### Werken met Kamerstukken

Kies **Kamerstukken onderzoeken**. Na een onzeker antwoord staat er **Online verder zoeken in Kamerstukken**. Gewone chatvragen starten geen externe zoekopdracht. Voor specifieke Kamerstukken verwijst de chat naar onderzoek. Algemene vragen over indiening kunnen lokaal worden beantwoord. Vraag apart naar het geldende recht als je ook in de lokale wetten wilt zoeken. Voor een zoekopdracht deelt Wetvia de ingevoerde zoektermen met Overheid.nl. Voor dossieronderzoek gebruikt Wetvia openbare nummers bij Overheid.nl en de Tweede Kamer. Gebruik geen persoonsgegevens of interne projectnamen als zoekterm. Zet `KAMER_ONLINE=false` om alle onderzoekroutes op de server uit te schakelen. Modelverwerking heeft een eigen instelling.

1. Zoek bijvoorbeeld op `36 571` of `volmachtstemmen`. Schakel **Alleen wetsvoorstellen** uit voor andere stukken. Kies het juiste stuk aan de hand van titel, nummer en publicatiedatum.
2. Kies **Bekijk verbanden en tijdlijn** om per stuk amendementen, wetsverwijzingen, debatten en stemmingen te verkennen. Open **Bron verband** om een koppeling te controleren. Met **Volg in deze browser** bewaar je lokaal een vergelijkingspunt. Vernieuw het dossier zelf om nieuwe of gewijzigde onderdelen te zien.
3. Kies **Analyseer dit stuk** voor onderzoek naar de behandeling. Je kunt ook kiezen voor uitleg, een vergelijking met geldend recht, een beslisnota, een voorstel of een memorie van toelichting. Geef de beleidsvraag en de gewenste invalshoek. Bij cloudgebruik moet je per analyse toestemming geven voor verwerking van deze vraag en de bronfragmenten. De onderzoekroute accepteert geen gespreksgeschiedenis.
4. Controleer de passages en open de officiële publicaties. Download het resultaat als tekstbestand met bronverwijzingen voordat je het venster sluit. De onderzoeksuitkomst komt niet in de opgeslagen chatgeschiedenis terecht.

De zoekfunctie gebruikt [KOOP SRU](https://repository.overheid.nl/sru) en leest XML van [Officiële bekendmakingen](https://zoek.officielebekendmakingen.nl/). Ze toont maximaal tien treffers uit de eerste 25 resultaten, met een vijfcijferig dossiernummer en een numeriek ondernummer. Een stuk dat alleen als pdf beschikbaar is of nog geen definitieve identificatie heeft, kan ontbreken. Bij de analyse worden ook de stukken 2 en 3 van hetzelfde dossier opgehaald als ze beschikbaar zijn. De weergegeven documentsoort komt uit de publicatiemetadata.

**Beperkingen.** Wetvia selecteert fragmenten. De publicatiedatum begrenst de selectie, maar bewijst geen actuele behandelstatus, volledige wijzigingsgeschiedenis of inwerkingtreding. Controleer latere amendementen, stemmingen en publicaties afzonderlijk. Een vergelijking vereist per punt een letterlijk citaat uit een Kamerstuk en uit een op de peildatum geldig artikel in de lokale index. De controle op citaten en enkele soorten getallen bewijst niet dat de interpretatie klopt. Een link met `://` of een herkend bedrag, een termijn of een artikelnummer zonder onderbouwing in de aangehaalde passages kan ertoe leiden dat het concept wordt weggelaten. Conceptteksten zijn nieuw geschreven en moeten juridisch worden getoetst.

Zie het [plan voor dossieronderzoek](docs/07-dossierverbanden.md) voor de bronnen, selectiegrenzen en volgfunctie.

**Techniek.** `POST /api/kamer/zoeken`, `POST /api/kamer/dossier` en `POST /api/kamer/analyse` vereisen expliciet `internet: true`. Voor een cloudanalyse is ook `cloud_toestemming: true` vereist. Gebruik voor beide velden JSON-booleans. De modelknop leest via `GET /api/models/{mode}` de lijst van de gekozen provider. Er wordt geen model gewisseld of gedownload. Bij ontbrekende embeddings probeert de antwoordfunctie lokale tekstzoekopdrachten en meldt die beperking. Zie `/api/docs` voor de schema's.

### Wat nog ontbreekt

- **Geen gecontroleerde evaluatieset.** `eval/data/dev-kern-concept.jsonl` bevat 28 agent-gemaakte vragen over het hele corpus. Elk gouden artikel is nagelezen in de geïngeste tekst, maar niemand met juridische kennis heeft de set gecontroleerd. De cijfers daaruit vergelijken varianten met elkaar; ze zeggen niet hoe goed Wetvia is. De tau-kalibratie weigert conceptdata met opzet.
- **Full-text search helpt weinig bij vragen in gewone taal.** PostgreSQL-ranking kent geen IDF, en de Nederlandse stemmer splitst geen samenstellingen ("vakantiedagen" vindt "vakantie" niet). Vector search doet het meeste werk.
- **Gemeentelijke regels (omgevingsplan, APV) en rechtspraak zitten niet in het corpus.**
- **De gedeelde kern is nog niet uitgetrokken.** Kamerchat kopieert de motor. Zie [#100](https://github.com/lucasabella/wetvia-ai/issues/100).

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
                     • EU-cloud: Mistral of Scaleway  • TK Open Data (OData v4)
```

Een antwoord komt alleen tot stand uit opgehaalde stukken. De verificatiestap controleert elk citaat tegen de bronnen die in diezelfde call zijn meegestuurd, zodat een verzonnen artikel of een verkeerd toegeschreven citaat niet door de pijplijn komt. Zakt de beste score onder de drempel, dan volgt een abstentie in plaats van een antwoord.

## Snelstart (wetten-app)

Nodig: Docker, uv, pnpm en een API-key van Mistral AI of Scaleway. Lokaal met Ollama kan ook, zie `.env.example`.

```bash
cp .env.example .env
# In .env: LLM_API_KEY, CLOUD_LLM_BASE_URL=https://api.mistral.ai/v1,
# CLOUD_LLM_MODEL=mistral-medium-latest, en LLM_MODEL= (leeg) zonder Ollama.
# Draait er al een Postgres op 5432? Zet POSTGRES_PORT en de poort in DATABASE_URL.

docker compose up -d --wait db
uv sync --all-packages --all-groups --all-extras   # extras: torch + sentence-transformers
(cd apps/api && DATABASE_URL=$(grep '^DATABASE_URL=' ../../.env | cut -d= -f2-) uv run alembic upgrade head)

uv run wetvia ingest bwb --preset kern     # 61 regelingen via de officiële BWB-SRU, ~1 minuut
uv run wetvia ingest bwb --preset bestuur  # 14 extra regelingen voor bestuur en wetgeving
uv run wetvia embed --max-batches 2000     # lokaal e5-large; op een M3 ~1 uur, eerste keer ~2 GB modeldownload

(cd apps/api && uv run uvicorn wetvia.bootstrap:app --port 8000)   # terminal 1
pnpm install && pnpm --filter @wetvia/web dev                      # terminal 2, open http://localhost:5173
```

`wetvia embed` is hervatbaar: stopt hij, start hem dan opnieuw. Hij gaat verder waar hij was.

### Kamerchat

Kamerchat heeft een eigen uv-workspace en lockfile en staat niet in CI. Deze stappen komen uit de Kamerchat-PR en zijn nog niet opnieuw gecontroleerd:

```bash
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
