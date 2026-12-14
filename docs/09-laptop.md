# Wetvia op je laptop

Pak de zip uit en open **Wetvia.html** in een recente versie van Chrome, Edge of Firefox. Gebruik het bestand uit de uitgepakte map. Een voorvertoning in een mailprogramma kan interactieve onderdelen blokkeren. Gebruik de tabbladen bovenaan om opnieuw te beginnen.

## Probeer deze vragen

1. **Hoeveel tijd heb ik om bezwaar te maken?** Lees de algemene termijn, open de passage over de aanvang van de termijn en controleer de uitzonderingen. Voor één bepaling kun je bijvoorbeeld *artikel 6:7 Awb* invoeren.
2. **Ik wil een buurtfeest in Utrecht organiseren.** Bekijk de melding voor een straatfeest en het evenementenloket. Vergelijk met de lokale bepalingen. Kies een andere gemeente en druk op *Zoek lokaal*.
3. **Welke documenten heb ik nodig voor een dakkapel?** Doe de officiële Vergunningcheck per activiteit. Kies de werkelijke uitkomst. Alleen bij *Vergunning aanvragen* verschijnt de lijst met gegevens en bijlagen. Kies daar de activiteit uit het loket. Voor een demonstratie kun je *Technische bouwactiviteit* bekijken. Dat dit voor jouw bouwwerk nodig is, staat daarmee nog niet vast. Open de citaten bij de controlepunten. Bewaar je lijst als tekst of gebruik de afdrukfunctie voor een pdf voordat je de route verlaat.
4. **Hoe dien ik een initiatiefwetsvoorstel in?** Open de bronnen bij het voorstel, de memorie van toelichting en de brief. De voorbeelden komen uit een werkelijk dossier. Voor indienen is de officiële procedure leidend.
5. Ga naar **Tweede Kamer** en klik op *Voorstellen bekijken*. Zoek in titel, documentnummer of dossier. Probeer het filter *Alleen initiatiefvoorstellen*. Klik voor de actuele lijst op *Actualiseer via Tweede Kamer*. Die handeling vraagt de registraties van dit kalenderjaar op. Kijk naar het label boven de resultaten. Als de verbinding mislukt, blijft de eerdere lijst staan.

## Bereik en privacy

De download bevat een selectie met peildatum **13 december 2026**. Er zijn 75 landelijke regelingen met 23.696 geldige tekstfragmenten, 84.143 artikelen uit 1.452 lokale regelingen in 342 gemeenten en 54.570 loketpagina's. De loketten zijn afkomstig van 384 organisaties, waaronder 338 gemeenten. Er ontbreken loketpagina's voor Leiderdorp, Olst-Wijhe, Wijdemeren en Zoeterwoude. Een Heusdense marktverordening heeft alleen een link. Een zoekopdracht zonder treffers bevestigt geen vrijstelling. Gemeentelijke omgevingsplannen en volledige adreschecks ontbreken.

De ingebouwde Kamerlijst telt 273 registraties van ontvangen voorstellen vanaf 1 januari 2026, inclusief 13 initiatiefvoorstellen. Ontvangst geeft geen uitsluitsel over publicatie, behandeling of inwerkingtreding. De online knop vernieuwt alleen de Kamerlijst voor deze sessie. Registraties kunnen achteraf wijzigen. Voor nieuwe wetsteksten en gemeentelijke bronnen is een nieuwe export nodig.

De laptopeditie zoekt lokaal en combineert officiële passages, vooraf opgestelde uitleg bij geselecteerde onderwerpen en stappenplannen. Voor andere onderwerpen toont ze vindplaatsen of meldt ze dat er onvoldoende onderbouwing is. Er draait geen vrij genererend taalmodel in het bestand. De afzonderlijke serverversie heeft een AI-chat. De webpagina verstuurt je zoekvraag vanuit deze download niet. De actualiseerknop gebruikt de openbare gegevensdienst van de Tweede Kamer en verzendt filters voor het kalenderjaar, documentsoorten en paginering. Externe links openen de betreffende website. Gebruik voor persoonsgegevens, bijlagen en indiening alleen het officiële loket. Afvinken bevestigt geen juridische juistheid of volledigheid.

## Voor ontwikkelaars

De webapp gebruikt de Wetvia-API en zet alle hulpmiddelen in de chat. Gebruik de stappen in `docs/08-vergunningen-en-kamer.md` voor de API en databronnen. De zelfstandige laptopeditie bouwt de interface uit `src/lib/features/desk` met een aparte lokale gegevenslaag. Gebruik een nieuwe lege uitvoermap per export. Voer vanuit de repository met de geïnstalleerde projectafhankelijkheden, de gevulde database en de twee officiële archieven de volgende opdrachten uit. Vervang de paden en stem de peildatum af op de archieven.

```bash
export DATA="$(mktemp -d)"
export BRONNEN=/pad/naar/de/bronbestanden
cd apps/api
uv run python scripts/export_laptop.py --peildatum 2026-12-13 --output "$DATA" \
  --apv "$BRONNEN/Wetvia-APV-2026-12-13.zip" --loketten "$BRONNEN/Wetvia-Loketten-2026-12-13.zip"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run --script scripts/build_semantic.py "$DATA"
cd ../web
node scripts/laptop.mjs "$DATA" "$BRONNEN/Wetvia.html"
node scripts/measure.mjs "$DATA" ../../eval/data/dev-kern-concept.jsonl
```

De export controleert de archiefbestanden en de koppeling van de documentcitaten aan de opgehaalde artikelen. De zoekindex gebruikt TF-IDF en een afgeknotte SVD met 160 dimensies. De browser controleert of de SHA-256 van het gecomprimeerde wettenbestand overeenkomt met de index. Een overeenkomst bevestigt de koppeling van de twee bestanden en zegt niets over de uitgever. De lokale rangschikking combineert woorden, juridische synoniemen, overeenkomst tussen vectoren en een kleine lijst gecontroleerde onderwerpen. Expliciete artikelverwijzingen volgen een afzonderlijke zoekroute.

Bij 28 conceptvragen vond de eenvoudige woordzoekfunctie in deze laptopeditie 6 keer het verwachte artikel in de eerste acht resultaten en 4 keer op plaats één. De combinatie kwam op 21 en 15. De ontwikkelvragen zijn gebruikt bij het afstellen. Ze hebben als peildatum 11 december en zijn vergeleken met de export van 13 december. Meet de juridische betrouwbaarheid apart op ongeziene vragen met beoordeling door juristen. De cijfers van de PostgreSQL-zoekroute staan in de backendhandleiding.

Voor de browsertest is Chromium van Playwright nodig. Vanuit `apps/web` controleert `node scripts/test-laptop.mjs "$BRONNEN/Wetvia.html"` het exportbestand via een tijdelijke lokale server. Met `CHROMIUM_PATH` kun je een bestaande Chromium-installatie kiezen. De test blokkeert extern verkeer en controleert onder meer of de lijst behouden blijft na een mislukte actualisatie. De afzonderlijke serverinterface heeft tests in `tests/browser`.
