# Plan voor dossieronderzoek in Wetvia

Een beleidsmedewerker kiest een Kamerstuk en wil weten welke tekst is gewijzigd, wat de Tweede Kamer heeft besproken en waarover zij heeft gestemd. De medewerker moet elke stap kunnen controleren en de onderbouwing kunnen meenemen in een concept.

## Uitvoering

1. **Bronnen ophalen.** Gebruik de publicatiegegevens en XML van Officiële bekendmakingen voor stukken en expliciete wetsverwijzingen. Vraag de Tweede Kamer via OData om zaken, agendapunten, activiteiten en besluiten. Beperk het onderzoek tot één gekozen dossier en peildatum.
2. **Verbanden vastleggen.** Geef documenten, wetsverwijzingen, debatten en stemmingen stabiele identificaties. Maak per verbinding duidelijk of er sprake is van hetzelfde dossier, een expliciete verwijzing of een vastgelegd besluit over een bepaald stuk. Een stemming over een amendement mag nooit de uitslag voor het hele voorstel worden.
3. **Onderzoeken en volgen.** Maak een klikbare weergave van de verbanden en een chronologische lijst. Laat gebruikers het bijbehorende officiële stuk openen en een ander stuk voor analyse kiezen. Bied een lokale volgfunctie met handmatig vernieuwen. Verstuur geen achtergrondverzoeken.
4. **Schrijven met bewijs.** Laat de gebruiker een amendement met het voorstel lezen, de wet vergelijken en de uitkomsten met bronverwijzingen downloaden. Neem alleen gecontroleerde dossierinformatie op in de analyse. Behandel een Kamerbesluit en de geldigheid van een wet afzonderlijk.
5. **Toetsen.** Test de koppeling met een echt dossier en met synthetische gegevens voor verkeerde dossiers, ontbrekende bronnen, gedeeltelijke uitval, verschillende peildata, gedeelde stemagenda's en dubbele verwijzingen. Controleer toetsenbordbediening, mobiel gebruik, toestemming, export, API-contract en regressies.

## Grenzen

Online onderzoek vereist een bewuste handeling. Alleen openbare identificaties gaan naar de bronhouders. De onderzoeksvraag blijft buiten de bronaanvragen. De cloudmodus vereist afzonderlijke toestemming voor de analyse. Een ontbrekend resultaat zegt niets over het bestaan van een gebeurtenis. Toon onvolledigheid en vermeld de peildatum. Laat voorstellen en conceptteksten juridisch beoordelen.

## Werking en selectiegrenzen

- De zoekfunctie verstuurt de gekozen openbare zoekterm. Het dossierverzoek bevat alleen het stuknummer, de peildatum en toestemming. De server gebruikt [KOOP SRU](https://repository.overheid.nl/sru), [Officiële bekendmakingen](https://zoek.officielebekendmakingen.nl/) en [Tweede Kamer Open Data](https://opendata.tweedekamer.nl/). Het overzicht werkt zonder taalmodel.
- Wetvia leest maximaal 100 recente publicaties en bij afkapping ook het gekozen stuk en de stukken 2 en 3. Uit maximaal 100 Kamerzaken komen de koppelingen met openbare, uitgevoerde activiteiten. De peildatum filtert op publicatie- en vergaderdatum. Latere correcties in de bron kunnen ook in een historisch overzicht staan.
- Een zichtbare wetsverwijzing vereist een expliciete link naar een BWBR-nummer in de XML van het basisvoorstel. Voor een inhoudelijke vergelijking met geldend recht gebruikt Wetvia de lokale wettenindex. Het overzicht bevat geen debattranscripties of uitspraken van afzonderlijke Kamerleden.
- Bij **Onderzoek verbanden en stemmingen** selecteert Wetvia maximaal twaalf directe verbanden van het gekozen stuk. De server toont geregistreerde stemuitslagen rechtstreeks. De overige gegevens gaan met bronfragmenten naar het gekozen model. Wetvia laat een analysepunt weg als een herkende datum, een stuknummer of een BWBR-nummer niet letterlijk in de aangehaalde dossierregels staat. Ook een afwijkende schrijfwijze van een datum kan daardoor wegvallen. De gebruiker beoordeelt de interpretatie.
- **Volg in deze browser** bewaart openbare nummers, peildatum en controlesommen in lokale browseropslag. Ook dossiernummers kunnen iets over je werk vertellen. Gebruik **Niet meer volgen** om een registratie te verwijderen. De vergelijking signaleert nieuwe en gewijzigde onderdelen bij handmatig vernieuwen. Ontbrekende onderdelen gelden niet als bewezen verwijderingen. Bij een waarschuwing over onvolledige bronnen blijft het vorige vergelijkingspunt behouden.

## Controlevoorbeeld

Zoek op `36 571` en kies het voorstel. Open **Bekijk verbanden en tijdlijn**. Volg het gewijzigde amendement naar de eerdere versie en controleer de eigen stemming van elk stuk via **Bron verband**. Schakel naar **Tijdlijn** en vergelijk de publicatiedatums met de vergaderdatums. Kies **Analyseer dit stuk** en controleer de bewijsregels in de download.
