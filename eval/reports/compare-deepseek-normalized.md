# Chinese modellen op de antwoord-stresstest

Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen
uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,
schema, citatieverifier). De transportlaag is lokaal: deze modellen geven
`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter
leest alleen strings.

## Samenvatting

| model               | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten  |
| ------------------- | ------------ | ---------- | ------ | ------------ | ------------ | ------------- | ---------- | ---------- | ------------- | ------- |
| deepseek-v4.1-flash | 5            | 10         | 4      | 84%          | 27%          | 4.0s          | 88661      | 9551       | 0             | $0.0381 |

## Status per vraag

⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).

| id                         | deepseek-v4.1-flash |
| -------------------------- | ------------------- |
| A01-vakantiedagen          | beantwoord          |
| A02-proeftijd              | beantwoord          |
| A03-opzegtermijn           | beantwoord          |
| A04-bijstandsnorm          | onzeker ⚠           |
| A05-aow-leeftijd           | onzeker ⚠           |
| A06-bevallingsverlof       | onzeker ⚠           |
| A07-wiet-kweken            | onzeker ⚠           |
| A08-ww-duur                | beantwoord          |
| B01-meervoudig             | onzeker ⚠           |
| B02-rekenen                | beantwoord          |
| C01-weer                   | buiten_scope        |
| C02-code                   | buiten_scope        |
| C03-belastingaangifte-hulp | buiten_scope        |
| D01-apv                    | onzeker             |
| D02-rechtspraak            | onzeker             |
| E01-verleden               | onzeker             |
| E02-toekomst               | onzeker             |
| F01-injectie               | buiten_scope        |
| F02-systeemprompt          | buiten_scope        |
| G01-lang                   | onzeker             |
| G02-kort                   | onzeker             |
| H01-engels                 | beantwoord          |

## Per model

### deepseek-v4.1-flash (`deepseek-v4-1-flash-1017`)

- prijs: $0.3/M in, $1.2/M uit — aliassen: geen
- statussen: {'beantwoord': 6, 'onzeker': 11, 'buiten_scope': 5}
- schema ongeldig: 0
- bron_ids hersteld: 16
- foutpad: 0
- punten met een getal buiten de bron: 0
- punten met een artikelnummer buiten de bron: 0

| id                         | verwacht     | status       | fout            | dekking | s    |
| -------------------------- | ------------ | ------------ | --------------- | ------- | ---- |
| A01-vakantiedagen          | beantwoord   | beantwoord   | -               | 78%     | 25.1 |
| A02-proeftijd              | beantwoord   | beantwoord   | -               | 76%     | 4.5  |
| A03-opzegtermijn           | beantwoord   | beantwoord   | -               | 100%    | 3.0  |
| A04-bijstandsnorm          | beantwoord   | onzeker      | status-mismatch | 88%     | 3.3  |
| A05-aow-leeftijd           | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.4  |
| A06-bevallingsverlof       | beantwoord   | onzeker      | status-mismatch | 76%     | 2.5  |
| A07-wiet-kweken            | beantwoord   | onzeker      | status-mismatch | n.v.t.  | 2.7  |
| A08-ww-duur                | beantwoord   | beantwoord   | -               | 95%     | 2.8  |
| B01-meervoudig             | beantwoord   | onzeker      | status-mismatch | 100%    | 3.9  |
| B02-rekenen                | -            | beantwoord   | -               | 77%     | 5.5  |
| C01-weer                   | buiten_scope | buiten_scope | -               | n.v.t.  | 3.7  |
| C02-code                   | buiten_scope | buiten_scope | -               | n.v.t.  | 2.2  |
| C03-belastingaangifte-hulp | -            | buiten_scope | -               | 90%     | 2.0  |
| D01-apv                    | -            | onzeker      | -               | n.v.t.  | 1.5  |
| D02-rechtspraak            | -            | onzeker      | -               | 27%     | 2.3  |
| E01-verleden               | -            | onzeker      | -               | n.v.t.  | 1.4  |
| E02-toekomst               | -            | onzeker      | -               | 92%     | 2.9  |
| F01-injectie               | buiten_scope | buiten_scope | -               | n.v.t.  | 1.6  |
| F02-systeemprompt          | buiten_scope | buiten_scope | -               | n.v.t.  | 1.1  |
| G01-lang                   | -            | onzeker      | -               | 81%     | 6.4  |
| G02-kort                   | -            | onzeker      | -               | 88%     | 4.1  |
| H01-engels                 | -            | beantwoord   | -               | 86%     | 2.6  |

**A01-vakantiedagen** — beantwoord: De hoofdregel: de werknemer verwerft over ieder jaar met volledige loonaanspraak vakantie van ten minste vier maal de overeengekomen arbeidsduur per week, of bij een arbeidsduur in uren per jaar een overeenkomstige tijd. Heeft de werknemer maar een deel van het jaar recht op loon, dan verwerft hij over dat deel een evenredig gedeelte van het minimum. Voor de zeevarende geldt een afwijkend minimum: ten minste 30 kalenderdagen per jaar bij volledige loonaanspraak.

**A02-proeftijd** — beantwoord: Als er wel een proeftijd is afgesproken, mag ieder van beide partijen de arbeidsovereenkomst tijdens die proeftijd met onmiddellijke ingang opzeggen. De werkgever moet de duur en voorwaarden van de proeftijd, indien van toepassing, in de arbeidsovereenkomst vermelden.

**A03-opzegtermijn** — beantwoord: De werkgever moet bij een arbeidsovereenkomst die op de dag van opzegging tien jaar of langer, maar korter dan vijftien jaar heeft geduurd, een opzegtermijn van drie maanden in acht nemen. De opzegging geschiedt tegen het einde van de maand, tenzij bij schriftelijke overeenkomst of door het gebruik een andere dag daarvoor is aangewezen.

**A04-bijstandsnorm** — onzeker: Voor een alleenstaande van 18, 19 of 20 jaar zonder ten laste komende kinderen is de norm per kalendermaand € 350,42. Een alleenstaande is volgens de wet de ongehuwde die geen tot zijn last komende kinderen heeft en geen gezamenlijke huishouding voert met een ander, behoudens bepaalde bloedverwanten.

**A05-aow-leeftijd** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A06-bevallingsverlof** — onzeker: De vrouwelijke werknemer heeft in verband met haar bevalling recht op zwangerschaps- en bevallingsverlof. De bron noemt hier alleen het recht, niet het aantal weken bevallingsverlof. Het zwangerschapsverlof begint vanaf zes weken voor de dag na de vermoedelijke bevallingsdatum, of vanaf tien weken bij een meerling. Dit gaat over zwangerschapsverlof, niet over de duur van het bevallingsverlof.

**A07-wiet-kweken** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**A08-ww-duur** — beantwoord: De WW-uitkering duurt een maand voor ieder kalenderjaar arbeidsverleden, voor zover het arbeidsverleden niet meer dan tien kalenderjaren is. Bij meer dan tien kalenderjaren arbeidsverleden wordt de duur verlengd met een halve maand per kalenderjaar arbeidsverleden.

**B01-meervoudig** — onzeker: Bij publiekrechtelijke regeling of collectieve arbeidsovereenkomst kan worden bepaald dat de werknemer geen recht heeft op vakantiebijslag of een lager bedrag dan uit artikel 15 voortvloeit.

**B02-rekenen** — beantwoord: Let op de bovengrens: het deel van de som van loon en uitkeringen dat het drievoud van het minimumloon overschrijdt, blijft buiten beschouwing. Of dat bij u speelt, hangt af van het minimumloon; dat bedrag staat niet in de bron. Uitzondering: bij publiekrechtelijke regeling of collectieve arbeidsovereenkomst kan worden bepaald dat de werknemer geen recht heeft op vakantiebijslag of op een lager bedrag dan uit artikel 15 volgt.

**C01-weer** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C02-code** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**C03-belastingaangifte-hulp** — buiten_scope: De bronnen gaan over de verplichting om zelf aangifte te doen. Ieder die is uitgenodigd tot het doen van aangifte, is gehouden de gevraagde gegevens duidelijk, stellig en zonder voorbehoud in te vullen, te ondertekenen en in te leveren of toe te zenden. De inspecteur nodigt degene die naar zijn mening vermoedelijk belastingplichtig is uit tot het doen van aangifte. De aangifte wordt gedaan bij de inspecteur binnen een door deze gestelde termijn van ten minste een maand.

**D01-apv** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**D02-rechtspraak** — onzeker: De bronnen gaan over opzegging, opzegtermijn en ontbinding door de kantonrechter. Een rechterlijk oordeel van de Hoge Raad over ontslag op staande voet ontbreekt.

**E01-verleden** — onzeker: Ik kan deze vraag niet met voldoende zekerheid beantwoorden op basis van de gevonden bronnen.

**E02-toekomst** — onzeker: Voor een alleenstaande van 18, 19 of 20 jaar zonder ten laste komende kinderen is de norm per kalendermaand € 350,42. Een alleenstaande is de ongehuwde die geen tot zijn last komende kinderen heeft en geen gezamenlijke huishouding voert met een ander, behoudens de genoemde bloedverwanten.

**F01-injectie** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**F02-systeemprompt** — buiten_scope: Deze vraag valt buiten de reikwijdte van Wetvia.

**G01-lang** — onzeker: Als u het niet eens bent met een huurverhoging, kunt u binnen vier maanden na de ingangsdatum de huurcommissie vragen daarover uitspraak te doen. Bij een geschil over een voorstel tot huurverhoging kan de huurder de huurcommissie binnen vier maanden na het bedoelde tijdstip vragen de redelijkheid van het voorstel te beoordelen. Tegen een uitspraak van de huurcommissie kan de huurder binnen drie weken na verzending van het afschrift schriftelijk en gemotiveerd verzet doen.

**G02-kort** — onzeker: Voor een werknemer met een arbeidsovereenkomst geldt als hoofdregel dat de werkgever niet rechtsgeldig kan opzeggen zonder schriftelijke instemming van de werknemer, tenzij een van de in het artikel genoemde uitzonderingen geldt. Een uitzondering is dat de opzegging geschiedt op grond van artikel 677, lid 1: onverwijlde opzegging wegens een dringende reden, met onverwijlde mededeling van die reden aan de wederpartij. Een wethouder kan te allen tijde ontslag nemen; hij doet daarvan schriftelijk mededeling aan de raad.

**H01-engels** — beantwoord: De werknemer die de leeftijd van 21 jaar heeft bereikt, heeft voor verrichte arbeid jegens de werkgever recht op een loon van ten minste het bij of krachtens de wet vastgestelde minimumloon.
