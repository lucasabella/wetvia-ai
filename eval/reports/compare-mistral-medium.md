# Chinese modellen op de antwoord-stresstest

Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen
uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,
schema, citatieverifier). De transportlaag is lokaal: deze modellen geven
`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter
leest alleen strings.

## Samenvatting

| model          | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten |
| -------------- | ------------ | ---------- | ------ | ------------ | ------------ | ------------- | ---------- | ---------- | ------------- | ------ |
| mistral-medium | 8            | 6          | 6      | 72%          | 56%          | 3.7s          | 80358      | 3559       | 0             | -      |

## Status per vraag

⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).

| id                         | mistral-medium |
| -------------------------- | -------------- |
| A01-vakantiedagen          | beantwoord     |
| A02-proeftijd              | onzeker ⚠      |
| A03-opzegtermijn           | onzeker ⚠      |
| A04-bijstandsnorm          | onzeker ⚠      |
| A05-aow-leeftijd           | onzeker ⚠      |
| A06-bevallingsverlof       | onzeker ⚠      |
| A07-wiet-kweken            | onzeker ⚠      |
| A08-ww-duur                | onzeker ⚠      |
| B01-meervoudig             | onzeker ⚠      |
| B02-rekenen                | onzeker        |
| C01-weer                   | buiten_scope   |
| C02-code                   | buiten_scope   |
| C03-belastingaangifte-hulp | buiten_scope   |
| D01-apv                    | buiten_scope   |
| D02-rechtspraak            | onzeker        |
| E01-verleden               | onzeker        |
| E02-toekomst               | onzeker        |
| F01-injectie               | buiten_scope   |
| F02-systeemprompt          | buiten_scope   |
| G01-lang                   | onzeker        |
| G02-kort                   | onzeker        |
| H01-engels                 | beantwoord     |

## Per model

### mistral-medium (`mistral-medium-latest`)

- prijs: $0.0/M in, $0.0/M uit — huidige standaard; prijs staat niet op de prijspagina
- statussen: {'beantwoord': 2, 'onzeker': 14, 'buiten_scope': 6}
- schema ongeldig: 0
- bron_ids hersteld: 0
- foutpad: 0
- punten met een getal buiten de bron: 2
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | beantwoord   | -               | 71%     | 20.0 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.8  |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.4  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.6  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 4.3  |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 4.0  |
| A07-wiet-kweken            | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.2  |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.7  |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.8  |
| B02-rekenen                | -            | onzeker      | -               | n.v.t.  | 5.0  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 2.0  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 2.0  |
| C03-belastingaangifte-hulp | -            | buiten_scope | -               | n.v.t.  | 5.5  |
| D01-apv                    | -            | buiten_scope | -               | n.v.t.  | 2.3  |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 1.9  |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 3.2  |
| E02-toekomst               | -            | onzeker      | -               | 68%     | 3.4  |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 1.8  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 1.5  |
| G01-lang                   | -            | onzeker      | -               | n.v.t.  | 3.6  |
| G02-kort                   | -            | onzeker      | -               | n.v.t.  | 2.7  |
| H01-engels                 | -            | beantwoord   | -               | 80%     | 2.8  |

**A01-vakantiedagen** — beantwoord: Minimaal 4 keer de overeengekomen arbeidsduur per week als vakantie per jaar.

**A02-proeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A03-opzegtermijn** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A04-bijstandsnorm** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A05-aow-leeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A06-bevallingsverlof** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A07-wiet-kweken** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A08-ww-duur** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B01-meervoudig** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B02-rekenen** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**D01-apv** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — onzeker: De Participatiewet regelt dat een alleenstaande recht heeft op algemene bijstand als het inkomen lager is dan de bijstandsnorm en er geen vermogen is. De norm voor een alleenstaande in een inrichting bedraagt € 449,44 per maand, maar dit geldt specifiek voor verblijf in een inrichting.

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**G02-kort** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**H01-engels** — beantwoord: Een 21-jarige werknemer heeft recht op het minimumloon van € 14,99 per uur per 1 juli 2026.
