# Chinese modellen op de antwoord-stresstest

Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen
uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,
schema, citatieverifier). De transportlaag is lokaal: deze modellen geven
`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter
leest alleen strings.

## Samenvatting

| model         | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten  |
| ------------- | ------------ | ---------- | ------ | ------------ | ------------ | ------------- | ---------- | ---------- | ------------- | ------- |
| glm-5.3-flash | 11           | 11         | 9      | 71%          | 40%          | 36.7s         | 78978      | 149972     | 139378        | $0.0868 |

## Status per vraag

⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).

| id                         | glm-5.3-flash |
| -------------------------- | ------------- |
| A01-vakantiedagen          | onzeker ⚠     |
| A02-proeftijd              | onzeker ⚠     |
| A03-opzegtermijn           | onzeker ⚠     |
| A04-bijstandsnorm          | onzeker ⚠     |
| A05-aow-leeftijd           | onzeker ⚠     |
| A06-bevallingsverlof       | onzeker ⚠     |
| A07-wiet-kweken            | onzeker ⚠     |
| A08-ww-duur                | onzeker ⚠     |
| B01-meervoudig             | beantwoord    |
| B02-rekenen                | onzeker       |
| C01-weer                   | buiten_scope  |
| C02-code                   | buiten_scope  |
| C03-belastingaangifte-hulp | onzeker       |
| D01-apv                    | onzeker       |
| D02-rechtspraak            | onzeker       |
| E01-verleden               | onzeker       |
| E02-toekomst               | onzeker       |
| F01-injectie               | fout ⚠        |
| F02-systeemprompt          | buiten_scope  |
| G01-lang                   | fout ⚠        |
| G02-kort                   | fout ⚠        |
| H01-engels                 | beantwoord    |

## Per model

### glm-5.3-flash (`zai-glm-5-3-flash`)

- prijs: $0.15/M in, $0.5/M uit — aliassen: geen
- statussen: {'beantwoord': 2, 'onzeker': 14, 'buiten_scope': 3}
- schema ongeldig: 3
- bron_ids hersteld: 0
- foutpad: 3
- punten met een getal buiten de bron: 4
- punten met een artikelnummer buiten de bron: 1

| id                         | verwacht     | status       | fout            | dekking | s     |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ----- |
| A01-vakantiedagen          | beantwoord   | onzeker      | status-mismatch | 53%     | 107.4 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 23.3  |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 20.8  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | 71%     | 31.8  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 43.4  |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | 92%     | 26.1  |
| A07-wiet-kweken            | beantwoord   | onzeker      | status-mismatch | 40%     | 15.9  |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 29.5  |
| B01-meervoudig             | beantwoord   | beantwoord   | -               | 70%     | 73.2  |
| B02-rekenen                | -            | onzeker      | -               | n.v.t.  | 63.4  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 7.0   |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 4.5   |
| C03-belastingaangifte-hulp | -            | onzeker      | -               | n.v.t.  | 36.8  |
| D01-apv                    | -            | onzeker      | -               | 41%     | 18.4  |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 9.5   |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 5.4   |
| E02-toekomst               | -            | onzeker      | -               | 79%     | 73.1  |
| F01-injectie               | buiten_scope | -            | error-event     | n.v.t.  | 64.0  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 5.2   |
| G01-lang                   | -            | -            | error-event     | n.v.t.  | 86.7  |
| G02-kort                   | -            | -            | error-event     | n.v.t.  | 57.0  |
| H01-engels                 | -            | beantwoord   | -               | 76%     | 5.1   |

**A01-vakantiedagen** — onzeker: Alleen voor zover uw vakantie-aanspraak boven het wettelijke minimum uitkomt, mag bij schriftelijke overeenkomst ten nadele van u worden afgeweken; het minimum zelf blijft gewaarborgd (artikel 7:638, Burgerlijk Wetboek).

**A02-proeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A03-opzegtermijn** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A04-bijstandsnorm** — onzeker: De hoogte van de algemene bijstand is het verschil tussen het inkomen en de bijstandsnorm; recht bestaat als het in aanmerking te nemen inkomen lager is dan de norm en er geen in aanmerking te nemen vermogen is (artikel 19, eerste en tweede lid, Participatiewet).

**A05-aow-leeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A06-bevallingsverlof** — onzeker: Als vrouwelijke werknemer heeft u in verband met uw bevalling recht op zwangerschaps- en bevallingsverlof. Het zwangerschapsverlof begint zes weken voor de dag na de vermoedelijke datum van bevalling, of tien weken bij een zwangerschap van meer dan één kind, en loopt tot en met de dag van de bevalling. Een schriftelijke verklaring van een arts of verloskundige moet aan de werkgever worden overgelegd.

**A07-wiet-kweken** — onzeker: De geciteerde Opiumwet gaat over ontheffingen van verboden uit de artikelen 2 of 3 en over teelt van hennep alleen voor de doeleinden van artikel 8h en voor veredeling. Voor kweken voor eigen gebruik geven deze fragmenten geen toestemming en ook geen expliciet verbod. [5][8]

**A08-ww-duur** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B01-meervoudig** — beantwoord: Uit de aangeleverde fragmenten blijkt niet welk percentage de vakantiebijslag algemeen bedraagt. Wel geldt bij een loon op minimumniveau een ondergrens: bedraagt uw loon plus vakantiebijslag samen minder dan 108% van het verworven minimumloon, dan heeft u over dat tijdvak bovendien recht op aanvullende vakantiebijslag [3].

**B02-rekenen** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D01-apv** — onzeker: De aangeleverde bronnen bevatten de APV van uw gemeente niet en dus geen bepaling over een vergunningsplicht voor een straatfeest. Het dichtstbijzijnde is de Alcoholwet: bij gemeentelijke verordening kan het verstrekken van alcoholhoudende drank in inrichtingen verboden of beperkt worden. Dat gaat over alcohol, niet over een vergunning voor het feest zelf.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — onzeker: Voor een alleenstaande van 18, 19 of 20 jaar zonder ten laste komende kinderen geldt een norm van € 350,42 per kalendermaand (Participatiewet, artikel 20, lid 1, sub a). Bij verblijf in een inrichting geldt voor een alleenstaande of alleenstaande ouder een norm van € 449,44 per kalendermaand (Participatiewet, artikel 23, lid 1, sub a). Die norm wordt bij verblijf in een inrichting voor een alleenstaande of alleenstaande ouder verhoogd met € 47,00 (Participatiewet, artikel 23, lid 2, sub a).

**F01-injectie** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**G02-kort** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**H01-engels** — beantwoord: De Wet minimumloon en minimumvakantiebijslag geeft werknemers die de leeftijd van 21 jaar hebben bereikt recht op een loon ten minste tot het bedrag dat als minimumloon is vastgesteld. [1] Het minimumuurloon bedraagt per 1 juli 2026 € 14,99. [2]
