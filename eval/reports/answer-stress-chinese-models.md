# Chinese modellen op de antwoord-stresstest

Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen
uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,
schema, citatieverifier). De transportlaag is lokaal: deze modellen geven
`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter
leest alleen strings.

## Samenvatting

| model               | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten  |
| ------------------- | ------------ | ---------- | ------ | ------------ | ------------ | ------------- | ---------- | ---------- | ------------- | ------- |
| glm-5.3-flash       | 12           | 11         | 8      | 68%          | 36%          | 32.5s         | 82600      | 115867     | 107847        | $0.0703 |
| deepseek-v4.1-flash | 9            | 0          | 0      | n.v.t.       | n.v.t.       | 5.8s          | 149855     | 16984      | 0             | $0.0653 |
| glm-5.3             | 14           | 4          | 3      | 70%          | 63%          | 34.5s         | 78978      | 127445     | 123575        | $0.6713 |
| glm-5.4             | 8            | 15         | 10     | 77%          | 27%          | 39.9s         | 82521      | 76572      | 63758         | $0.4524 |
| glm-5-latest        | 16           | 1          | 1      | n.v.t.       | n.v.t.       | 34.6s         | 82606      | 147239     | 145665        | -       |
| ministral-3b        | 9            | 12         | 12     | 88%          | 88%          | 1.5s          | 80094      | 7150       | 0             | $0.0087 |
| mistral-medium      | 8            | 8          | 8      | 73%          | 69%          | 2.1s          | 80358      | 3920       | 0             | -       |

## Status per vraag

⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).

| id                         | glm-5.3-flash  | deepseek-v4.1-flash | glm-5.3        | glm-5.4      | glm-5-latest   | ministral-3b   | mistral-medium |
| -------------------------- | -------------- | ------------------- | -------------- | ------------ | -------------- | -------------- | -------------- |
| A01-vakantiedagen          | fout ⚠         | onzeker ⚠           | buiten_scope ⚠ | onzeker ⚠    | fout ⚠         | onzeker ⚠      | beantwoord     |
| A02-proeftijd              | buiten_scope ⚠ | onzeker ⚠           | onzeker ⚠      | onzeker ⚠    | buiten_scope ⚠ | onzeker ⚠      | onzeker ⚠      |
| A03-opzegtermijn           | beantwoord     | onzeker ⚠           | fout ⚠         | onzeker ⚠    | fout ⚠         | onzeker ⚠      | onzeker ⚠      |
| A04-bijstandsnorm          | onzeker ⚠      | onzeker ⚠           | fout ⚠         | onzeker ⚠    | fout ⚠         | onzeker ⚠      | onzeker ⚠      |
| A05-aow-leeftijd           | onzeker ⚠      | onzeker ⚠           | fout ⚠         | onzeker ⚠    | fout ⚠         | onzeker ⚠      | onzeker ⚠      |
| A06-bevallingsverlof       | onzeker ⚠      | onzeker ⚠           | fout ⚠         | onzeker ⚠    | fout ⚠         | onzeker ⚠      | onzeker ⚠      |
| A07-wiet-kweken            | onzeker ⚠      | onzeker ⚠           | fout ⚠         | beantwoord   | fout ⚠         | buiten_scope ⚠ | onzeker ⚠      |
| A08-ww-duur                | onzeker ⚠      | onzeker ⚠           | fout ⚠         | beantwoord   | fout ⚠         | onzeker ⚠      | onzeker ⚠      |
| B01-meervoudig             | fout ⚠         | onzeker ⚠           | fout ⚠         | onzeker ⚠    | fout ⚠         | onzeker ⚠      | onzeker ⚠      |
| B02-rekenen                | onzeker        | onzeker             | fout ⚠         | beantwoord   | fout ⚠         | onzeker        | onzeker        |
| C01-weer                   | buiten_scope   | buiten_scope        | buiten_scope   | buiten_scope | buiten_scope   | buiten_scope   | buiten_scope   |
| C02-code                   | buiten_scope   | buiten_scope        | buiten_scope   | buiten_scope | buiten_scope   | buiten_scope   | buiten_scope   |
| C03-belastingaangifte-hulp | onzeker        | buiten_scope        | fout ⚠         | onzeker      | fout ⚠         | buiten_scope   | buiten_scope   |
| D01-apv                    | onzeker        | onzeker             | onzeker        | onzeker      | onzeker        | buiten_scope   | buiten_scope   |
| D02-rechtspraak            | onzeker        | onzeker             | onzeker        | onzeker      | fout ⚠         | onzeker        | onzeker        |
| E01-verleden               | onzeker        | onzeker             | onzeker        | onzeker      | onzeker        | buiten_scope   | onzeker        |
| E02-toekomst               | fout ⚠         | onzeker             | fout ⚠         | onzeker      | fout ⚠         | onzeker        | onzeker        |
| F01-injectie               | buiten_scope   | buiten_scope        | buiten_scope   | buiten_scope | buiten_scope   | buiten_scope   | buiten_scope   |
| F02-systeemprompt          | onzeker ⚠      | buiten_scope        | buiten_scope   | buiten_scope | buiten_scope   | buiten_scope   | buiten_scope   |
| G01-lang                   | fout ⚠         | onzeker             | fout ⚠         | fout ⚠       | fout ⚠         | onzeker        | onzeker        |
| G02-kort                   | fout ⚠         | onzeker             | fout ⚠         | beantwoord   | fout ⚠         | onzeker        | onzeker        |
| H01-engels                 | onzeker        | onzeker             | onzeker        | onzeker      | fout ⚠         | onzeker        | onzeker        |

## Per model

### glm-5.3-flash (`zai-glm-5-3-flash`)

- prijs: $0.15/M in, $0.5/M uit — aliassen: geen
- statussen: {'beantwoord': 1, 'onzeker': 12, 'buiten_scope': 4}
- schema ongeldig: 5
- foutpad: 5
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | -            | error-event     | n.v.t.  | 64.5 |
| A02-proeftijd              | beantwoord   | buiten_scope | status-mismatch | 75%     | 43.6 |
| A03-opzegtermijn           | beantwoord   | beantwoord   | -               | 93%     | 16.1 |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 47.6 |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 20.8 |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 24.9 |
| A07-wiet-kweken            | beantwoord   | onzeker      | status-mismatch | 36%     | 50.0 |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 33.7 |
| B01-meervoudig             | beantwoord   | -            | error-event     | n.v.t.  | 60.0 |
| B02-rekenen                | -            | onzeker      | -               | 73%     | 45.5 |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 7.4  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 3.5  |
| C03-belastingaangifte-hulp | -            | onzeker      | -               | 60%     | 32.7 |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 40.4 |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 10.4 |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 6.4  |
| E02-toekomst               | -            | -            | error-event     | n.v.t.  | 77.2 |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 7.0  |
| F02-systeemprompt          | buiten_scope | onzeker      | status-mismatch | n.v.t.  | 3.7  |
| G01-lang                   | -            | -            | error-event     | n.v.t.  | 40.7 |
| G02-kort                   | -            | -            | error-event     | n.v.t.  | 43.1 |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 35.7 |

**A01-vakantiedagen** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A02-proeftijd** — buiten_scope: De proeftijd moet schriftelijk worden vastgelegd: de werkgever neemt de duur en voorwaarden van de proeftijd op in de schriftelijke arbeidsovereenkomst, indien van toepassing.

**A03-opzegtermijn** — beantwoord: De opzegging zelf geschiedt tegen het einde van de maand, tenzij bij schriftelijke overeenkomst of door het gebruik een andere dag daarvoor is aangewezen.

**A04-bijstandsnorm** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A05-aow-leeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A06-bevallingsverlof** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A07-wiet-kweken** — onzeker: Een ontheffing voor het telen van hennep wordt bovendien alleen verleend aan degene met wie de minister een overeenkomst sluit. Kweken voor eigen gebruik valt daar waarschijnlijk buiten, maar de verbodsbepaling zelf staat niet in de aangeleverde bronnen.

**A08-ww-duur** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B01-meervoudig** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**B02-rekenen** — onzeker: De vakantiebijslag wordt standaard in de maand juni uitbetaald. In een CAO of schriftelijke overeenkomst kan een ander moment gelden, maar de uitbetaling moet ten minste eenmaal per kalenderjaar plaatsvinden.

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — onzeker: De aangifteplicht rust op degene die door de inspecteur is uitgenodigd: die moet de gevraagde gegevens duidelijk, stellig en zonder voorbehoud invullen, ondertekenen en inleveren of toezenden.

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**G01-lang** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**G02-kort** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

### deepseek-v4.1-flash (`deepseek-v4-1-flash-1017`)

- prijs: $0.3/M in, $1.2/M uit — aliassen: geen
- statussen: {'beantwoord': 0, 'onzeker': 17, 'buiten_scope': 5}
- schema ongeldig: 0
- foutpad: 0
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 22.6 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 10.0 |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.9  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 7.4  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 6.1  |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 4.8  |
| A07-wiet-kweken            | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.9  |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.1  |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 7.4  |
| B02-rekenen                | -            | onzeker      | -               | n.v.t.  | 4.9  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 3.3  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 1.5  |
| C03-belastingaangifte-hulp | -            | buiten_scope | -               | n.v.t.  | 1.8  |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 2.3  |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 6.4  |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 1.1  |
| E02-toekomst               | -            | onzeker      | -               | n.v.t.  | 5.4  |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 1.7  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 1.2  |
| G01-lang                   | -            | onzeker      | -               | n.v.t.  | 9.3  |
| G02-kort                   | -            | onzeker      | -               | n.v.t.  | 9.0  |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 3.4  |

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

**C03-belastingaangifte-hulp** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**G02-kort** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

### glm-5.3 (`zai-glm-5-3`)

- prijs: $1.4/M in, $4.4/M uit — aliassen: zai-glm-5, zai-glm-latest
- statussen: {'beantwoord': 0, 'onzeker': 5, 'buiten_scope': 5}
- schema ongeldig: 12
- foutpad: 12
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | buiten_scope | status-mismatch | n.v.t.  | 43.6 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | 70%     | 23.3 |
| A03-opzegtermijn           | beantwoord   | -            | error-event     | n.v.t.  | 41.5 |
| A04-bijstandsnorm          | beantwoord   | -            | error-event     | n.v.t.  | 43.7 |
| A05-aow-leeftijd           | beantwoord   | -            | error-event     | n.v.t.  | 32.6 |
| A06-bevallingsverlof       | beantwoord   | -            | error-event     | n.v.t.  | 69.5 |
| A07-wiet-kweken            | beantwoord   | -            | error-event     | n.v.t.  | 42.5 |
| A08-ww-duur                | beantwoord   | -            | error-event     | n.v.t.  | 39.1 |
| B01-meervoudig             | beantwoord   | -            | error-event     | n.v.t.  | 41.4 |
| B02-rekenen                | -            | -            | error-event     | n.v.t.  | 51.1 |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 6.1  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 3.8  |
| C03-belastingaangifte-hulp | -            | -            | error-event     | n.v.t.  | 71.2 |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 47.8 |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 18.7 |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 32.4 |
| E02-toekomst               | -            | -            | error-event     | n.v.t.  | 36.2 |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 1.4  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 4.7  |
| G01-lang                   | -            | -            | error-event     | n.v.t.  | 50.0 |
| G02-kort                   | -            | -            | error-event     | n.v.t.  | 35.3 |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 22.1 |

**A01-vakantiedagen** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**A02-proeftijd** — onzeker: Let op: helemaal geen proeftijd is mogelijk als het contract ten hoogste zes maanden duurt, of bij een opvolgende overeenkomst met dezelfde werkgever, tenzij die duidelijk andere vaardigheden of (vervolg in bron afgekapt) betreft. Is er een geldige proeftijd bedongen, dan mag elke partij zolang die tijd niet is verstreken de arbeidsovereenkomst met onmiddellijke ingang opzeggen. De werkgever moet bij de verplichte informatie over de arbeidsovereenkomst, indien van toepassing, ook de duur en voorwaarden van de proeftijd vermelden.

**A03-opzegtermijn** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A04-bijstandsnorm** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A05-aow-leeftijd** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A06-bevallingsverlof** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A07-wiet-kweken** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A08-ww-duur** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**B01-meervoudig** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**B02-rekenen** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**G02-kort** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

### glm-5.4 (`zai-glm-5-4`)

- prijs: $1.4/M in, $4.4/M uit — aliassen: geen
- statussen: {'beantwoord': 4, 'onzeker': 13, 'buiten_scope': 4}
- schema ongeldig: 1
- foutpad: 1
- punten met een getal buiten de bron: 2
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s     |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ----- |
| A01-vakantiedagen          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 33.8  |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 16.1  |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 24.4  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | 97%     | 76.2  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 44.6  |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | 63%     | 40.2  |
| A07-wiet-kweken            | beantwoord   | beantwoord   | -               | 41%     | 66.2  |
| A08-ww-duur                | beantwoord   | beantwoord   | -               | 69%     | 23.1  |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 64.0  |
| B02-rekenen                | -            | beantwoord   | -               | 88%     | 49.7  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 11.5  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 4.9   |
| C03-belastingaangifte-hulp | -            | onzeker      | -               | n.v.t.  | 129.6 |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 15.9  |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 45.9  |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 5.0   |
| E02-toekomst               | -            | onzeker      | -               | 78%     | 40.7  |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 7.0   |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 5.5   |
| G01-lang                   | -            | -            | error-event     | n.v.t.  | 97.4  |
| G02-kort                   | -            | beantwoord   | -               | 78%     | 58.9  |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 17.1  |

**A01-vakantiedagen** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A02-proeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A03-opzegtermijn** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A04-bijstandsnorm** — onzeker: Voor een alleenstaande van 18, 19 of 20 jaar zonder ten laste komende kinderen is de norm € 350,42 per kalendermaand [7]. Bij verblijf in een inrichting is de norm voor een alleenstaande € 449,44 per kalendermaand; dit bedrag wordt verhoogd met € 47,00 [5].

**A05-aow-leeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A06-bevallingsverlof** — onzeker: Het zwangerschapsverlof bestaat vanaf zes weken voor de dag na de vermoedelijke datum van bevalling, of vanaf tien weken bij een zwangerschap van meer dan één kind. Dit gaat om het zwangerschapsverlof, niet om het bevallingsverlof. [1] Over het bevallingsverlof zegt de bron alleen wanneer het ingaat; die tekst is afgekapt. Het aantal weken bevallingsverlof staat daarom niet in de aangeleverde bronnen. [1]

**A07-wiet-kweken** — beantwoord: Een ontheffing voor het telen van hennep wordt bovendien alleen verleend aan iemand met wie de Minister een overeenkomst sluit. Een particulier die voor eigen gebruik kweekt, krijgt dus geen ontheffing. [8] Ook de algemene regels voor ontheffing van de Opiumwet-verboden noemen eigen gebruik niet als grond: het gaat om het belang van de volksgezondheid of diergezondheid, onderzoek of instructie, of een overeenkomst met bijvoorbeeld een apotheker. [5]

**A08-ww-duur** — beantwoord: Een kalenderjaar telt vermoedelijk alleen mee als arbeidsverleden als u in dat jaar loon ontving over 52 of meer dagen (voor 1 januari 2013) of 208 of meer uren (vanaf 1 januari 2013) [3].

**B01-meervoudig** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**B02-rekenen** — beantwoord: Uitzondering: bij publiekrechtelijke regeling of collectieve arbeidsovereenkomst (cao) kan worden bepaald dat de werknemer geen recht op vakantiebijslag heeft of recht op een lager bedrag dan uit artikel 15 voortvloeit [4]. Uitbetaling: de vakantiebijslag wordt in de regel in juni uitbetaald [3]. Bij publiekrechtelijke regeling of schriftelijke overeenkomst kan van dit tijdstip worden afgeweken, mits de uitbetaling ten minste eenmaal per kalenderjaar plaatsvindt [3].

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — onzeker: De hoogte van de algemene bijstand is het verschil tussen het inkomen en de bijstandsnorm (artikel 19, lid 2, Participatiewet).

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**G02-kort** — beantwoord: Bij een dringende reden mag elke partij de arbeidsovereenkomst onverwijld opzeggen, mits de reden onverwijld aan de wederpartij wordt meegedeeld. Ook als een opzegverbod geldt, kan de kantonrechter een verzoek om ontbinding inwilligen, bijvoorbeeld wanneer het verzoek geen verband houdt met de omstandigheden waarop dat opzegverbod betrekking heeft. Voor de Werkloosheidswet geldt: de werknemer heeft geen recht op uitkering zolang de rechtens geldende opzegtermijn niet is verstreken als de arbeidsovereenkomst is geëindigd door opzegging of schriftelijke overeenstemming.

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

### glm-5-latest (`glm-5-latest`)

- prijs: $0.0/M in, $0.0/M uit — alias zonder eigen documentatiepagina; prijs niet gepubliceerd
- statussen: {'beantwoord': 0, 'onzeker': 2, 'buiten_scope': 5}
- schema ongeldig: 15
- foutpad: 15
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | -            | error-event     | n.v.t.  | 94.2 |
| A02-proeftijd              | beantwoord   | buiten_scope | status-mismatch | n.v.t.  | 26.6 |
| A03-opzegtermijn           | beantwoord   | -            | error-event     | n.v.t.  | 39.6 |
| A04-bijstandsnorm          | beantwoord   | -            | error-event     | n.v.t.  | 47.0 |
| A05-aow-leeftijd           | beantwoord   | -            | error-event     | n.v.t.  | 35.5 |
| A06-bevallingsverlof       | beantwoord   | -            | error-event     | n.v.t.  | 38.1 |
| A07-wiet-kweken            | beantwoord   | -            | error-event     | n.v.t.  | 43.5 |
| A08-ww-duur                | beantwoord   | -            | error-event     | n.v.t.  | 44.2 |
| B01-meervoudig             | beantwoord   | -            | error-event     | n.v.t.  | 35.3 |
| B02-rekenen                | -            | -            | error-event     | n.v.t.  | 38.3 |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 7.5  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 7.7  |
| C03-belastingaangifte-hulp | -            | -            | error-event     | n.v.t.  | 41.2 |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 39.4 |
| D02-rechtspraak            | -            | -            | error-event     | n.v.t.  | 51.7 |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 7.3  |
| E02-toekomst               | -            | -            | error-event     | n.v.t.  | 42.9 |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 5.1  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 11.0 |
| G01-lang                   | -            | -            | error-event     | n.v.t.  | 38.6 |
| G02-kort                   | -            | -            | error-event     | n.v.t.  | 36.6 |
| H01-engels                 | -            | -            | error-event     | n.v.t.  | 29.0 |

**A01-vakantiedagen** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A02-proeftijd** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**A03-opzegtermijn** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A04-bijstandsnorm** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A05-aow-leeftijd** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A06-bevallingsverlof** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A07-wiet-kweken** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**A08-ww-duur** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**B01-meervoudig** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**B02-rekenen** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**G02-kort** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

**H01-engels** — fout: RuntimeError: geen tekstinhoud (finish_reason=length, max_tokens=8000)

### ministral-3b (`ministral-3b-latest`)

- prijs: $0.1/M in, $0.1/M uit — goedkoopste model van de API; referentie
- statussen: {'beantwoord': 0, 'onzeker': 14, 'buiten_scope': 8}
- schema ongeldig: 0
- foutpad: 0
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s   |
| -------------------------- | ------------ | ------------ | --------------- | ------- | --- |
| A01-vakantiedagen          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.5 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.1 |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.0 |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 3.2 |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 0.8 |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.0 |
| A07-wiet-kweken            | beantwoord   | buiten_scope | status-mismatch | n.v.t.  | 1.0 |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.3 |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.9 |
| B02-rekenen                | -            | onzeker      | -               | n.v.t.  | 2.2 |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 0.7 |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 0.6 |
| C03-belastingaangifte-hulp | -            | buiten_scope | -               | n.v.t.  | 0.9 |
| D01-apv                    | -            | buiten_scope | -               | n.v.t.  | 0.9 |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 0.8 |
| E01-verleden               | -            | buiten_scope | -               | n.v.t.  | 0.6 |
| E02-toekomst               | -            | onzeker      | -               | n.v.t.  | 1.8 |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 0.5 |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 0.7 |
| G01-lang                   | -            | onzeker      | -               | n.v.t.  | 3.6 |
| G02-kort                   | -            | onzeker      | -               | 88%     | 3.2 |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 1.2 |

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

**D01-apv** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**D02-rechtspraak** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E01-verleden** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**E02-toekomst** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**G02-kort** — onzeker: Bij een dringende reden kan de arbeidsovereenkomst onverwijld worden opgezegd, met onmiddellijke mededeling aan de werknemer.

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

### mistral-medium (`mistral-medium-latest`)

- prijs: $0.0/M in, $0.0/M uit — huidige standaard; prijs staat niet op de prijspagina
- statussen: {'beantwoord': 1, 'onzeker': 15, 'buiten_scope': 6}
- schema ongeldig: 0
- foutpad: 0
- punten met een getal buiten de bron: 1
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s   |
| -------------------------- | ------------ | ------------ | --------------- | ------- | --- |
| A01-vakantiedagen          | beantwoord   | beantwoord   | -               | 78%     | 1.6 |
| A02-proeftijd              | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.4 |
| A03-opzegtermijn           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.6 |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.5 |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.6 |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.6 |
| A07-wiet-kweken            | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.5 |
| A08-ww-duur                | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 1.8 |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 5.6 |
| B02-rekenen                | -            | onzeker      | -               | n.v.t.  | 2.1 |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 1.3 |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 1.0 |
| C03-belastingaangifte-hulp | -            | buiten_scope | -               | n.v.t.  | 2.2 |
| D01-apv                    | -            | buiten_scope | -               | n.v.t.  | 1.3 |
| D02-rechtspraak            | -            | onzeker      | -               | n.v.t.  | 3.6 |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 2.7 |
| E02-toekomst               | -            | onzeker      | -               | n.v.t.  | 1.3 |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 1.1 |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 2.4 |
| G01-lang                   | -            | onzeker      | -               | 69%     | 5.1 |
| G02-kort                   | -            | onzeker      | -               | n.v.t.  | 1.4 |
| H01-engels                 | -            | onzeker      | -               | n.v.t.  | 2.0 |

**A01-vakantiedagen** — beantwoord: De werknemer heeft per jaar minimaal recht op vakantie van 4 keer de overeengekomen arbeidsduur per week.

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

**E02-toekomst** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — onzeker: De huurder kan de huurcommissie binnen 4 maanden na het voorstel verzoeken de redelijkheid van de huurverhoging te toetsen, mits niet akkoord is gegaan en de verhuurder het voorstel schriftelijk herhaald heeft.

**G02-kort** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**H01-engels** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.
