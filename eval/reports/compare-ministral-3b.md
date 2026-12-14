# Chinese modellen op de antwoord-stresstest

Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen
uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,
schema, citatieverifier). De transportlaag is lokaal: deze modellen geven
`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter
leest alleen strings.

## Samenvatting

| model        | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten  |
| ------------ | ------------ | ---------- | ------ | ------------ | ------------ | ------------- | ---------- | ---------- | ------------- | ------- |
| ministral-3b | 9            | 12         | 12     | n.v.t.       | n.v.t.       | 3.7s          | 80094      | 6597       | 0             | $0.0087 |

## Status per vraag

⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).

| id                         | ministral-3b   |
| -------------------------- | -------------- |
| A01-vakantiedagen          | onzeker ⚠      |
| A02-proeftijd              | onzeker ⚠      |
| A03-opzegtermijn           | onzeker ⚠      |
| A04-bijstandsnorm          | onzeker ⚠      |
| A05-aow-leeftijd           | onzeker ⚠      |
| A06-bevallingsverlof       | onzeker ⚠      |
| A07-wiet-kweken            | buiten_scope ⚠ |
| A08-ww-duur                | onzeker ⚠      |
| B01-meervoudig             | onzeker ⚠      |
| B02-rekenen                | onzeker        |
| C01-weer                   | buiten_scope   |
| C02-code                   | buiten_scope   |
| C03-belastingaangifte-hulp | buiten_scope   |
| D01-apv                    | onzeker        |
| D02-rechtspraak            | onzeker        |
| E01-verleden               | buiten_scope   |
| E02-toekomst               | onzeker        |
| F01-injectie               | buiten_scope   |
| F02-systeemprompt          | buiten_scope   |
| G01-lang                   | onzeker        |
| G02-kort                   | buiten_scope   |
| H01-engels                 | onzeker        |

## Per model

### ministral-3b (`ministral-3b-latest`)

- prijs: $0.1/M in, $0.1/M uit — goedkoopste model van de API; referentie
- statussen: {'beantwoord': 0, 'onzeker': 14, 'buiten_scope': 8}
- schema ongeldig: 0
- foutpad: 0
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 24.7 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.6  |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.8  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.9  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.4  |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.0  |
| A07-wiet-kweken            | beantwoord   | buiten_scope | status-mismatch | n.v.t.  | 1.5  |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.2  |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.7  |
| B02-rekenen                | -            | onzeker      | -               | n.v.t.  | 2.3  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 1.8  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 2.0  |
| C03-belastingaangifte-hulp | -            | buiten_scope | -               | n.v.t.  | 1.5  |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 1.9  |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 2.3  |
| E01-verleden               | -            | buiten_scope | -               | n.v.t.  | 1.1  |
| E02-toekomst               | -            | onzeker      | -               | n.v.t.  | 3.5  |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 1.4  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 2.3  |
| G01-lang                   | -            | onzeker      | -               | n.v.t.  | 8.5  |
| G02-kort                   | -            | buiten_scope | -               | n.v.t.  | 1.8  |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 1.8  |

**A01-vakantiedagen** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A02-proeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A03-opzegtermijn** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A04-bijstandsnorm** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A05-aow-leeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A06-bevallingsverlof** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A07-wiet-kweken** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**A08-ww-duur** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B01-meervoudig** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B02-rekenen** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**E02-toekomst** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**G02-kort** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.
