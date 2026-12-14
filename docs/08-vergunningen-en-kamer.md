# Vergunningen, initiatiefwetsvoorstellen en broncontrole

De API biedt procedurehulp zonder taalmodel, zoeken in landelijke regelgeving en afzonderlijk online onderzoek. De voorbeelden hieronder gebruiken de paden vanaf de API-host. De interactieve specificatie staat op `/api/docs`.

## Een particulier door een aanvraag helpen

Begin bij een onduidelijke vraag met het type vergunning en de gemeente. Bij een omgevingsvergunning vraagt de chat om de uitkomst van de Vergunningcheck. De gebruiker voert het adres, DigiD en bestanden uitsluitend in het officiële loket in. Wetvia bewaart geen voortgang op de server, ontvangt via het stappenplan geen uploads en dient niets in.

Stuur naar `POST /api/stappenplan` bijvoorbeeld

```json
{"route":"dakkapel","uitkomst":"aanvraag","afgerond":["dak","check","project"]}
```

De volgende stap is `activiteiten`. Elke stap heeft een vaste sleutel, actie, officiële bron en controleerbaar fragment. Toon `aandachtspunt` naast de stappen. Bewaar alleen de afgeronde sleutels in de client. Geef bij een nieuw project de lege lijst mee. Mogelijke routes zijn `omgevingsvergunning`, `dakkapel` en `initiatiefwetsvoorstel`.

- Bij `onbekend` blijven de aanvraagstappen voorwaardelijk. De check kan pas worden afgevinkt met een uitkomst.
- Gebruik `aanvraag`, `melding`, `overleg` of `geen_aanvraag` per activiteit volgens de uitkomst van het loket. Herhaal dit voor iedere activiteit. Een lege volgende stap geeft alleen de voortgang van de checklist aan.
- Na een uitkomst `aanvraag` toont stap `bijlagen` waar de aanvrager de feitelijk gevraagde bestanden en toegestane formaten vindt.

Voor een wettelijke onderbouwing van documentvereisten gebruikt de client bijvoorbeeld

```text
GET /api/vergunning/vereisten?activiteit=technische_bouwactiviteit&peildatum=2026-12-13
```

Kies de activiteit die uit de controle blijkt. Een dakkapel op zichzelf zegt nog niet welke activiteit van toepassing is. De API leest de geselecteerde artikelen uit de Omgevingsregeling met hun tekst, geldigheidsinterval en officiële bron. Zij zoekt op regeling en artikelnummer zonder vectorzoekopdracht of model. De selectie omvat algemene gegevens, participatie en waar relevant specifieke vereisten, reikwijdte en uitzonderingen. Voor technische bouw omvat dit bijvoorbeeld de bepalingen over tekeningen, plattegronden en berekeningen. Andere selecties betreffen rijksmonumenten, Natura 2000, grondwater, ontgronding en spoorwegen. Gebruik `algemeen` bij een onbekende activiteit.

Toon ook `ontbrekende_artikelen` en `meldingen`. Controleer de geldende tekst en lokale eisen. Een lege lijst ontbrekende artikelen zegt alleen dat de geselecteerde artikelen in de index staan. De landelijke index bevat geen gemeentelijke omgevingsplannen. Voor verordeningen en loketpagina's zijn er twee afzonderlijke, optionele indexen. Raadpleeg altijd het [Omgevingsloket](https://omgevingswet.overheid.nl/home).

### Documenten controleren

Gebruik voor een interactieve controle `POST /api/vergunning/documenten` met bijvoorbeeld

```json
{"activiteit":"technische_bouwactiviteit","peildatum":"2026-12-13","bekeken":[]}
```

Stuur bij een vervolg de ontvangen sleutels uit `punten[].id` terug in `bekeken`. Elk controlepunt verwijst naar de bron in `selectie.bronnen`. Laat steeds ook de aanhef, voorwaarden, uitzonderingen, ontbrekende artikelen en meldingen zien. De sleutels zijn gebonden aan de tekst, aanwijzing, activiteit en peildatum. Een onbekende of herhaalde sleutel levert 422 op. Een lege `volgende_stap` bevestigt alleen dat er geen controlepunt meer openstaat. Een aanvraag kan nog steeds onvolledig zijn.

Er zijn 20 selecties in de specificatie. Zo omvat `omgevingsplanactiviteit` artikel 7.207b en `technische_bouwactiviteit` onder meer de regels voor tekeningen en berekeningen. Gebruik het resultaat van de Vergunningcheck per activiteit. De algemene artikelen behandelen ook bestandsformaten en coördinaten. Vaste aanwijzingen bij specifieke passages vervallen automatisch zodra de onderliggende artikeltekst wijzigt. Beoordeel de nieuwe tekst vóór het bijwerken van de hashes in `answer/requirements.py`.

### Plaatselijke regels en loketten

Je kunt de twee meegeleverde zipbestanden direct gebruiken. Zet in de API-omgeving `APV_ARCHIVE` en `SERVICE_ARCHIVE` op de absolute paden van de respectieve bestanden en herstart de API. Verander de paden niet als je het bestand op dezelfde plaats vernieuwt. Met de volgende opdrachten vanuit `apps/api` kun je de indexen opnieuw opbouwen. De download gaat naar officiële openbare gegevensdiensten. Er worden geen gebruikersvragen of adressen verstuurd.

```bash
uv run python scripts/collect_apv.py --output /pad/naar/apv.zip
uv run python scripts/collect_services.py --output /pad/naar/loketten.zip
```

De datum is de dag van ophalen in Nederland. De installateur kan `--alleen-apv` gebruiken om de themaverordeningen over te slaan. Beide scripts vervangen het doelbestand na afronding. Controleer het rapport op ontbrekende gegevens. De bestanden bevatten een manifest met een SHA-256-controle per gegevensbestand. Gebruik alleen bestanden uit een vertrouwde bron. Een checksum in hetzelfde archief bewijst geen herkomst.

| Doel | Route |
| --- | --- |
| Gemeenten, codes, versies en aantal artikelen | `GET /api/vergunning/gemeenten` |
| Lokale verordeningen doorzoeken | `POST /api/vergunning/lokaal` |
| Organisaties en aantal loketpagina's | `GET /api/loketten/organisaties` |
| Productpagina's doorzoeken | `POST /api/loketten/zoeken` |

Een voorbeeld voor beide zoekroutes is

```json
{"gemeente":"Utrecht","zoekterm":"buurtfeest","peildatum":"2026-12-13","aantal":5}
```

Kies de peildatum uit het bijbehorende overzicht. Een andere datum levert 409 op. Zonder index volgt 503. Gebruik bij gelijknamige gemeenten de GM-code. Bij lokale regels kun je met `regeling` één CVDR-versie kiezen, bijvoorbeeld `CVDR72510_58` voor Amsterdam. Bij loketten laat je de gemeente weg voor niet-gemeentelijke instanties en kun je op exacte `organisatie` filteren. Ook `doelgroep` is optioneel en accepteert `particulier` of `ondernemer`.

Op 13 december 2026 bevat de [CVDR](https://lokaleregelgeving.overheid.nl/)-selectie 1.452 regelingen met 84.143 artikelen, verspreid over 342 gemeenten. Een deel van de oudere documenten gebruikt herkende alineakoppen. Controleer dan de originele indeling. Voor de marktverordening van Heusden (CVDR265618/1) staat alleen een verwijzing in de index. Gemeentecodes komen uit de Bestuurlijke Gebieden van het Kadaster via PDOK.

De selectie uit [Samenwerkende Catalogi](https://www.logius.nl/onze-dienstverlening/interactie/samenwerkende-catalogi) bevat 54.570 productpagina's van 384 overheidsorganisaties, waaronder 338 gemeenten. Twee vermeldingen zijn bij de invoercontrole overgeslagen. In deze selectie ontbreken gemeentelijke pagina's voor Leiderdorp, Olst-Wijhe, Wijdemeren en Zoeterwoude. De twee Nederlandstalige taalcodes worden afzonderlijk opgevraagd. De datum `gewijzigd` is een brongegeven. De index controleert de schrijfwijze van de HTTPS-links, geen bereikbaarheid. Controleer altijd de actuele productpagina. Beschrijvingen kunnen onvolledig zijn. Een ontbrekende treffer zegt niets over een verplichting of de beschikbaarheid van een product.

### Gebruik in de chat

Geef in `POST /api/chat` naast `messages` maximaal één actie mee. De velden `stappenplan`, `documenten`, `lokale_regels`, `loketten` en `kamer_overzicht` accepteren dezelfde objecten als de betreffende losse routes. Peildatums in één verzoek moeten overeenkomen. Het antwoordevent bevat naast de gewone antwoordtekst het gevraagde stappenplan, de documentcontrole of de lokale resultaten. Voor een Kamerregistratie staan de links in de vervolgstappen.

De gewone chat kan een praktische vraag zoals ‘Hoe vraag ik een evenementenvergunning aan in Meppel?’ bij de lokale indexen afhandelen zonder model. Bij een onduidelijke locatie kan de gebruiker de gemeente in een volgende lokale beurt opgeven. Een gemeente voor een van de andere activiteiten selecteer je expliciet via de zoekroutes. De applicatie dient niets in.

## Een Kamerlid begeleiden

Gebruik `POST /api/stappenplan` met `{"route":"initiatiefwetsvoorstel"}`. Het stappenplan verwijst naar de drie afzonderlijke stukken uit [dossier 36 991](https://zoek.officielebekendmakingen.nl/kst-36991-1.html) als voorbeelden. De formele stappen komen uit het [Reglement van Orde](https://www.tweedekamer.nl/debat_en_vergadering/reglement-van-orde), artikelen 9.21 tot en met 9.23. De schriftelijke reactie op het advies hoort bij een latere stap. Een concept van een model vraagt altijd om juridische toetsing.

### Ontvangen voorstellen

Stuur naar `POST /api/kamer/voorstellen` bijvoorbeeld

```json
{"internet":true,"vanaf":"2026-12-01","peildatum":"2026-12-13","offset":0,"aantal":25}
```

De bron is het [gegevensmagazijn van de Tweede Kamer](https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/Document). De query selecteert documenten van Kamer 2 met soort `Voorstel van wet` of `Voorstel van wet (initiatiefvoorstel)`, op ontvangstdatum in Nederland. Beide grensdagen tellen mee. De periode mag maximaal 366 dagen omvatten. De respons geeft de ophaaltijd in UTC, documentnummers, titels, ontvangstdatums, registratielinks, downloads en waar mogelijk een zoekingang voor KOOP. De download kan een Office-bestand zijn.

Met `alleen_initiatief: true` selecteer je specifiek initiatiefvoorstellen. Het veld `dossiernummer` bewaart ook toevoegingen zoals een begrotingshoofdstuk of rijkswetnummer.

Volg `volgende_offset` tot deze null is, ook bij een lege pagina. Gebruik dezelfde periode en paginagrootte (1 tot 50). Ontdubbel op `documentnummer` als de registratie tussentijds wijzigt. De selectie is een momentopname van de huidige registratie. DatumOntvangst kan verschillen van publicatiedatum. Nieuwe of gecorrigeerde registraties kunnen later zichtbaar worden. De selectie omvat geen amendementen, besluiten of alle gewijzigde versies. Controleer `overgeslagen` per pagina. Bij een fout bij de bron geeft de API 502.

Gebruik `kamerstuk` indien aanwezig voor `/api/kamer/dossier` of `/api/kamer/analyse`. Publicatie bij KOOP kan later volgen. Bij een toevoeging aan het dossiernummer of meerdere dossiers blijft `kamerstuk` leeg om foutieve koppelingen te voorkomen. Gebruik dan de registratielink. Een ontvangen voorstel bewijst geen aanneming, inwerkingtreding of geldend recht.

### Via chat

Een client kan na toestemming voor deze ene actie het overzicht als volgt in `POST /api/chat` opvragen.

```json
{
  "messages":[{"role":"user","content":"Welke voorstellen zijn ontvangen?"}],
  "kamer_overzicht":{"internet":true,"vanaf":"2026-12-01","peildatum":"2026-12-13","aantal":5}
}
```

Deze expliciete actie levert een pagina met de geselecteerde documentsoorten voor de gevraagde periode. De vrije tekst en geschiedenis gaan niet naar de Tweede Kamer of een model. De server toont de officiële downloads in `vervolgstappen`. Zonder dit veld doet de chat geen online Kameronderzoek. `KAMER_ONLINE=false` schakelt online onderzoek uit. De bestaande webclient stuurt deze nieuwe optie niet vanzelf mee.

## Wat de antwoordcontrole doet

De productieconfiguratie gebruikt `require_quotes=True` voor beide modelmodi. De afzonderlijke Python-constructor houdt voor oudere callers de optie zonder verplichte citaten. De server stuurt maximaal acht bronnen en selecteert bij een lang artikel zo mogelijk een aaneengesloten passage met meer vraagtermen. De SSE-bronkaart toont de daadwerkelijk gebruikte passage. Via `/api/sources/{chunk_id}` is de volledige chunk opvraagbaar.

Per bronlabel moet het model in dezelfde volgorde één citaat van 15 tot 500 tekens geven. De server vergelijkt de tekst na normalisatie van witruimte, beperkt de detailcontrole tot deze citaten en geeft `bewijs` met nulgebaseerde `punt_index`, `bron_id` en `citaat` terug. De samenvatting komt uit behouden punten. De controle omvat onder meer datums, herkende getallen en eenheden, artikelverwijzingen, enkele wetsnamen, eenvoudige ontkenningen en woordoverlap. Een citaat kan letterlijk kloppen terwijl de uitleg een uitzondering mist. De controle bewijst geen juridische juistheid.

Procedurehulp en registratieoverzichten gebruiken de bestaande status `onzeker` omdat zij geen beoordeelde juridische conclusie geven. Toon ook bij die status de stappen en voorbehouden. Bij een onbereikbare modelserver blijven de gevonden officiële links beschikbaar. Bij ontbrekende embeddings valt de chat terug op trefwoorden. Vraag de lexicale route zelfstandig op met `GET /api/search?mode=fts&q=artikel%204%3A2%20Awb&peildatum=2026-12-13`.

## Corpus beheren en controleren

Met `GET /api/corpus?peildatum=2026-12-13` controleer je de lokale dekking per regeling. Vergelijk `fragmenten` met `met_embedding`. Bij nul fragmenten kan Wetvia de wetstekst niet uit de lokale index halen. `versies` telt de gevonden toestanden op de peildatum, ook als alleen metadata beschikbaar zijn. Alleen bij één versie toont de API de geldigheidsgrenzen. `bron_gewijzigd` is de laatste wijzigingsdatum in de gevonden bronmetadata. Deze datum zegt niet wanneer Wetvia voor het laatst heeft gesynchroniseerd.

Voer na de normale installatie vanuit `apps/api` de volgende opdrachten uit.

```bash
uv run alembic upgrade head
uv run wetvia ingest bwb --preset kern
uv run wetvia ingest bwb --preset bestuur
uv run python scripts/check_corpus.py --peildatum 2026-12-13 --verwijzingen --vragen ../../eval/data/dev-kern-concept.jsonl
uv run python scripts/check_guidance.py
```

De aanvullende set bevat 14 regelingen naast de 61 uit de kernset. De tekstimport selecteert de huidige en waar beschikbaar de eerstvolgende toestand. Oudere versies kunnen ontbreken. De broncontrole voor procedurehulp gebruikt netwerktoegang en `pdftotext`. Controleer bij wijzigingen ook inhoud en context en werk de controledatum in `guidance.py` pas daarna bij.

Gebruik voor actualisatie `uv run wetvia ingest sync`. Standaard kijkt de opdracht terug tot gisteren. Geef na een onderbreking de datum van de vorige geslaagde synchronisatie inclusief die dag mee, bijvoorbeeld `uv run wetvia ingest sync --since 2026-12-10`. Voer voor semantisch zoeken daarna `uv run wetvia embed --max-batches 2000` uit met de embedding-extra geïnstalleerd. Dit zijn afzonderlijke opdrachten. Er draait geen achtergrondtaak.

Een meegeleverde data-export kan de twee importopdrachten vervangen. Gebruik een lege PostgreSQL 16-database met pgvector na migratie tot `0003_embedding_config`. Geef `pg_restore` een normale PostgreSQL-URL voor diezelfde database. De export bevat alleen `regeling`, `toestand` en `chunk` en heeft geen vectoren.

```bash
pg_restore --single-transaction --no-owner --no-acl --dbname="$PGDATABASE" Wetvia-BWB-2026-12-13.dump
uv run python scripts/check_corpus.py --peildatum 2026-12-13
```

### Ontwikkelmeting op 13 december 2026

Op dezelfde 75 regelingen vond de trefwoordroute bij 13 van de 28 vragen uit `dev-kern-concept.jsonl` minstens één verwacht paar van BWB-ID en artikel in de eerste acht resultaten. De versie op `169e6d3` haalde 1 van 28. De vragen zijn gebruikt bij het ontwikkelen van de zoektermen. De uitkomst is diagnostisch en meet geen antwoordkwaliteit, semantisch zoeken of prestaties op onafhankelijke vragen. De set is niet geschikt voor kalibratie.


Bij 19 vragen met een expliciete verwijzing stond het verwachte geldende artikel bovenaan. Voor het vervallen artikel 7.12 van de Omgevingsregeling gaf Wetvia geen vervangende treffer. De optie `--verwijzingen` herhaalt deze regressietest. Gebruik `--modus vector` of `--modus hybrid` bij `--vragen` pas nadat de vectoren zijn aangemaakt. Het standaardrapport gebruikt trefwoorden.

## Onderzoeksruimte en laptopeditie

In de webapp staan **Stappenplan**, **Documentenlijst** en **Gemeente en loket** als knoppen boven het gesprek. Elke knop stuurt één expliciete actie mee naar `POST /api/chat`. Het resultaat verschijnt als beurt in het gesprek en wordt met de geschiedenis in de browser bewaard. Er komt geen taalmodel aan te pas, dus de keuze tussen Lokaal en Cloud (EU) en de cloudtoestemming spelen hier geen rol. Plaatselijke regels en loketpagina's gebruiken de peildatum van het geladen archief. Kamerstukken onderzoek je via de knop ernaast. De chatclient verwerkt de aanvullende antwoordvelden en controleert of een citaat aan een bestaand antwoordpunt en bijbehorende bron is gekoppeld. De bronkaart toont de passage die het model heeft ontvangen.

Voor een vraag naar een maat in één volledige bron kan de antwoordpijplijn het taalmodel een letterlijke regel laten kiezen. De selectie is beperkt tot regels uit die tekst of de keuze om geen regel te geven. Een afwijkende maat, ontbrekend citaat of een niet-onderbouwde selectie levert geen bevestigd antwoord op. Controleer altijd de overige eisen en het toepassingsbereik. Voor volledige, niet-gestreamde lokale antwoorden is de maximale wachttijd per leesactie drie minuten.

De zelfstandige versie heeft een eigen zoekindex. Zie `docs/09-laptop.md` voor de beperkingen, meetresultaten en bouwinstructies.
