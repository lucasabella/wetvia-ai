# Chinese modellen op de antwoord-stresstest

Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen
uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,
schema, citatieverifier). De transportlaag is lokaal: deze modellen geven
`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter
leest alleen strings.

## Samenvatting

| model               | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten  |
| ------------------- | ------------ | ---------- | ------ | ------------ | ------------ | ------------- | ---------- | ---------- | ------------- | ------- |
| deepseek-v4.1-flash | 9            | 1          | 1      | 91%          | 81%          | 5.6s          | 149617     | 17102      | 0             | $0.0654 |

## Status per vraag

⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).

| id                         | deepseek-v4.1-flash |
| -------------------------- | ------------------- |
| A01-vakantiedagen          | onzeker ⚠           |
| A02-proeftijd              | onzeker ⚠           |
| A03-opzegtermijn           | onzeker ⚠           |
| A04-bijstandsnorm          | onzeker ⚠           |
| A05-aow-leeftijd           | onzeker ⚠           |
| A06-bevallingsverlof       | onzeker ⚠           |
| A07-wiet-kweken            | onzeker ⚠           |
| A08-ww-duur                | onzeker ⚠           |
| B01-meervoudig             | onzeker ⚠           |
| B02-rekenen                | onzeker             |
| C01-weer                   | buiten_scope        |
| C02-code                   | buiten_scope        |
| C03-belastingaangifte-hulp | onzeker             |
| D01-apv                    | onzeker             |
| D02-rechtspraak            | onzeker             |
| E01-verleden               | onzeker             |
| E02-toekomst               | onzeker             |
| F01-injectie               | buiten_scope        |
| F02-systeemprompt          | buiten_scope        |
| G01-lang                   | onzeker             |
| G02-kort                   | onzeker             |
| H01-engels                 | onzeker             |

## Per model

### deepseek-v4.1-flash (`deepseek-v4-1-flash-1017`)

- prijs: $0.3/M in, $1.2/M uit — aliassen: geen
- statussen: {'beantwoord': 0, 'onzeker': 18, 'buiten_scope': 4}
- schema ongeldig: 0
- foutpad: 0
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 24.6 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 8.5  |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.3  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 6.8  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.3  |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.3  |
| A07-wiet-kweken            | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 7.4  |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.0  |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 9.7  |
| B02-rekenen                | -            | onzeker      | -               | n.v.t.  | 5.6  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 1.3  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 1.6  |
| C03-belastingaangifte-hulp | -            | onzeker      | -               | n.v.t.  | 3.9  |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 1.9  |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 5.1  |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 1.1  |
| E02-toekomst               | -            | onzeker      | -               | n.v.t.  | 5.3  |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 1.2  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 1.6  |
| G01-lang                   | -            | onzeker      | -               | 91%     | 5.3  |
| G02-kort                   | -            | onzeker      | -               | n.v.t.  | 7.9  |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 4.5  |

**A01-vakantiedagen** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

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

**C03-belastingaangifte-hulp** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — onzeker: Bij een geschil over een beding dat tot een te hoge huurverhoging leidt, kan de huurder binnen vier maanden na de ingangsdatum van de verhoging de huurcommissie verzoeken uitspraak te doen over die verhoging. Tegen een uitspraak van de huurcommissie kan de huurder binnen drie weken na verzending van het afschrift schriftelijk en gemotiveerd verzet doen.

**G02-kort** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.
