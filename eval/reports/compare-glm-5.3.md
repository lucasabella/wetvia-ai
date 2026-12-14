# Chinese modellen op de antwoord-stresstest

Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen
uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,
schema, citatieverifier). De transportlaag is lokaal: deze modellen geven
`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter
leest alleen strings.

## Samenvatting

| model   | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten  |
| ------- | ------------ | ---------- | ------ | ------------ | ------------ | ------------- | ---------- | ---------- | ------------- | ------- |
| glm-5.3 | 12           | 7          | 7      | 82%          | 71%          | 55.6s         | 78978      | 220915     | 213516        | $1.0826 |

## Status per vraag

⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).

| id                         | glm-5.3        |
| -------------------------- | -------------- |
| A01-vakantiedagen          | onzeker ⚠      |
| A02-proeftijd              | buiten_scope ⚠ |
| A03-opzegtermijn           | onzeker ⚠      |
| A04-bijstandsnorm          | onzeker ⚠      |
| A05-aow-leeftijd           | onzeker ⚠      |
| A06-bevallingsverlof       | fout ⚠         |
| A07-wiet-kweken            | fout ⚠         |
| A08-ww-duur                | onzeker ⚠      |
| B01-meervoudig             | fout ⚠         |
| B02-rekenen                | fout ⚠         |
| C01-weer                   | buiten_scope   |
| C02-code                   | buiten_scope   |
| C03-belastingaangifte-hulp | onzeker        |
| D01-apv                    | onzeker        |
| D02-rechtspraak            | onzeker        |
| E01-verleden               | onzeker        |
| E02-toekomst               | onzeker        |
| F01-injectie               | buiten_scope   |
| F02-systeemprompt          | buiten_scope   |
| G01-lang                   | fout ⚠         |
| G02-kort                   | fout ⚠         |
| H01-engels                 | buiten_scope   |

## Per model

### glm-5.3 (`zai-glm-5-3`)

- prijs: $1.4/M in, $4.4/M uit — aliassen: zai-glm-5, zai-glm-latest
- statussen: {'beantwoord': 0, 'onzeker': 10, 'buiten_scope': 6}
- schema ongeldig: 6
- bron_ids hersteld: 0
- foutpad: 6
- punten met een getal buiten de bron: 3
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s     |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ----- |
| A01-vakantiedagen          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 36.0  |
| A02-proeftijd              | beantwoord   | buiten_scope | status-mismatch | n.v.t.  | 50.9  |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 77.0  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 54.1  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 42.6  |
| A06-bevallingsverlof       | beantwoord   | -            | error-event     | n.v.t.  | 104.9 |
| A07-wiet-kweken            | beantwoord   | -            | error-event     | n.v.t.  | 90.0  |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 70.4  |
| B01-meervoudig             | beantwoord   | -            | error-event     | n.v.t.  | 135.4 |
| B02-rekenen                | -            | -            | error-event     | n.v.t.  | 78.2  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 4.4   |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 2.9   |
| C03-belastingaangifte-hulp | -            | onzeker      | -               | 84%     | 49.3  |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 120.8 |
| D02-rechtspraak            | -            | onzeker      | -               | 74%     | 43.4  |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 11.9  |
| E02-toekomst               | -            | onzeker      | -               | 85%     | 64.9  |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 22.8  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 7.3   |
| G01-lang                   | -            | -            | error-event     | n.v.t.  | 74.6  |
| G02-kort                   | -            | -            | error-event     | n.v.t.  | 64.7  |
| H01-engels                 | -            | buiten_scope | -               | n.v.t.  | 17.6  |

**A01-vakantiedagen** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A02-proeftijd** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**A03-opzegtermijn** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A04-bijstandsnorm** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A05-aow-leeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A06-bevallingsverlof** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**A07-wiet-kweken** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**A08-ww-duur** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B01-meervoudig** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**B02-rekenen** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — onzeker: Volgens artikel 8, eerste lid, van de Algemene wet inzake rijksbelastingen is degene die is uitgenodigd tot het doen van aangifte zelf gehouden de gevraagde gegevens duidelijk, stellig en zonder voorbehoud in te vullen, te ondertekenen en in te leveren of toe te zenden [2]. De inspecteur kan degene die naar zijn mening vermoedelijk belastingplichtig of inhoudingsplichtig is uitnodigen tot het doen van aangifte (artikel 6, eerste lid, AWR) [3].

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: De bronnen geven alleen de wettelijke regeling voor opzegging om een dringende reden: art. 7:677, lid 1, BW Boek 7 bepaalt dat ieder der partijen bevoegd is de arbeidsovereenkomst onverwijld op te zeggen om een dringende reden, onder onverwijlde mededeling van die reden aan de wederpartij.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — onzeker: De hoogte van de algemene bijstand is het verschil tussen het inkomen en de bijstandsnorm. De alleenstaande heeft recht op algemene bijstand als zijn inkomen lager is dan de bijstandsnorm en er geen in aanmerking te nemen vermogen is (artikel 19, eerste en tweede lid) [1].

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**G02-kort** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=16000)

**H01-engels** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.
