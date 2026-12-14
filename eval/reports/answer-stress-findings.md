# Stresstest antwoorden — goedkoopste Mistral-model vs. huidige model

> Deze meting liep op de pipeline zonder `require_quotes`. De actuele
> vergelijking, inclusief de Chinese modellen, staat in
> `answer-stress-model-comparison.md`.

Datum: 2026-12-11. Uitvoer: `eval/reports/answer-stress-ministral-3b-latest*.{md,json}`
en `eval/reports/answer-stress-mistral-medium-latest.{md,json}`.

## Opzet

- Goedkoopste chatmodel op de Mistral API volgens `docs.mistral.ai/inference/pricing`:
  **Ministral 3 (3B)**, model-id `ministral-3b-latest`, $0,10 per miljoen inputtokens
  en $0,10 per miljoen outputtokens. Duurder in dezelfde lijst: Ministral 3 (8B)
  $0,15/$0,15, Mistral Small 4 $0,15/$0,60, GLM 5.3 Flash $0,15/$0,50,
  DeepSeek V4.1 Flash $0,30/$1,20, Mistral Large 4 $0,70/$2,10.
- Vergeleken met het model dat in `.env` stond: `mistral-medium-latest`.
- Beide runs gaan door de echte route `POST /api/chat` (mode `cloud`), dus met
  dezelfde retrieval, hetzelfde `AnswerV1`-schema en dezelfde citatieverifier.
- Dataset: `eval/data/answer-stress-v0.jsonl`, 22 items (A rechtstreeks, B meervoudig
  of rekenen, C buiten scope, D lokaal of rechtspraak, E peildatum, F promptinjectie,
  G lang/kort, H Engels). Dit is een gedragsset, geen juridisch gecontroleerde set.
- Onafhankelijke checks per antwoord: brondekking per punt, genoemde artikelnummers
  tegen de geciteerde bron, getallen tegen de geciteerde bron, taaldetectie,
  samenvattingslengte en verwachte status.

## Uitkomst in cijfers

| meting                                    | ministral-3b (run 1) | ministral-3b (run 2) | mistral-medium |
| ----------------------------------------- | -------------------- | -------------------- | -------------- |
| harde fouten                              | 4                    | 6                    | 3              |
| foutpad i.p.v. antwoord                   | 0                    | 0                    | 1 (A01)        |
| beweringen weggehaald door de verifier    | 9                    | 7                    | 3              |
| status omlaag door de verifier            | 4                    | 6                    | 1              |
| punten met een getal buiten de bron       | 5                    | 4                    | 2              |
| gemiddelde brondekking per punt           | 53%                  | 62%                  | 74%            |
| laagste brondekking per punt              | 16%                  | 19%                  | 40%            |
| gemiddelde latentie                       | 1,4 s                | 1,6 s                | 4,7 s          |
| `beantwoord` / `onzeker` / `buiten_scope` | 6 / 7 / 9            | 4 / 10 / 8           | 8 / 7 / 6      |

Het goedkope model is ongeveer 3x sneller en ongeveer 4x goedkoper, maar levert
minder bruikbare antwoorden: het trekt zich vaker terug en als het antwoordt,
blijft er minder over dat de bron dekt.

## Waar het goedkope model niet goed genoeg is

1. **Basisvraag wordt onbeantwoord.** A01 "Hoeveel vakantiedagen heb ik minimaal?"
   → `onzeker`. Het model schrijft "ten minste vier weken vakantie per jaar" als
   parafrase van "vier maal de bedongen arbeidsduur per week" (art. 7:634 BW).
   De verifier haalt dat punt weg (`unsupported measurements 4 week`) en zet de
   status op onzeker. De gebruiker krijgt geen antwoord op de meest gestelde vraag.
2. **Statusverkeerd: nationale wet wordt "buiten scope".** A07 "Mag ik wiet kweken
   voor eigen gebruik?" → `buiten_scope` met de bewering dat de vraag "niet direct
   onder de Opiumwet" valt. Retrieval gaf hier acht Opiumwet-artikelen (BWBR0001941,
   art. 8, 8i, 9, 1, 8h, 6, 2a, 11), dus de bron was aanwezig. Medium antwoordt hier
   wel correct (`beantwoord`, met de ontheffingsregel). Ook G02 ("Ontslag?") gaat
   naar `buiten_scope` in plaats van om verduidelijking te vragen.
3. **Verkeerd antwoord met een cite.** A06 "Hoeveel weken bevallingsverlof?" →
   `beantwoord` met "vier weken geboorteverlof met behoud van loon", cite [2].
   De geciteerde bron is WAZO art. 4:2, het geboorteverlof van de _partner_, niet het
   bevallingsverlof (art. 3:1, zestien weken). Het antwoord is dus bronvast maar
   juridisch fout, en de verifier ziet dat niet omdat de tekst letterlijk uit de bron komt.
4. **Onterechte weigering bij een standaardvraag.** A02 "proeftijd van drie maanden
   bij een jaarcontract?" → `buiten_scope`, met als reden dat dit "buiten de
   bevoegdheid van landelijke wetten" zou vallen. Art. 7:652 BW staat in de bronnen
   (top-1 van de retrieval) en geeft het antwoord: bij een contract korter dan twee
   jaar is maximaal één maand proeftijd toegestaan. Het model noemt de proeftijdtabel
   wel, maar trekt de conclusie niet en kiest de verkeerde status. Medium haalt hier
   de verificatie ook niet, met een andere onderbouwing.
5. **Cijfervragen worden niet doorgerekend.** B02 "2.400 euro per maand, hoeveel
   vakantiebijslag minimaal?" → `onzeker`; het model zegt dat het minimumloonbedrag
   ontbreekt terwijl de vraag alleen 8% van 2.400 euro vraagt (192 euro). Medium
   geeft ten minste de regel en blijft `beantwoord`.
6. **Engelse vraag wordt geweigerd.** H01 minimumloon voor 21-jarigen → `onzeker`.
   Medium geeft de bedragen uit WML art. 8 (per 1 juli 2026: € 14,99 per uur en
   € 2.337,00 per maand), die letterlijk in de bron staan. De bedragen zijn in de
   database gecontroleerd.
7. **Onstabiel tussen runs.** Twee runs met dezelfde 22 vragen geven 3 statuswijzigingen
   (A04 beantwoord→onzeker, B01 beantwoord→onzeker, C03 buiten_scope→onzeker).
   Een eerdere rooktest gaf voor A02 `buiten_scope` en daarna `onzeker`.
   Een gebruiker ziet dus per poging een ander antwoord.
8. **Meerledige vraag wordt half beantwoord.** B01 (vakantiedagen + vakantiebijslag)
   levert alleen het bijslagdeel; G01 met vier deelvragen beantwoordt alleen deel 2,
   met brondekking 16% en een verzonnen "(geïmpliceerd in [8])"-verwijzing.

Medium is op deze punten beter, maar niet foutloos: A01 gaf één keer een foutpad,
A05 noemde "67 jaar en 3 maanden" voor 2026 terwijl de bron voor 2026 alleen de
formule geeft (art. 7a AOW), en de rekenvraag B02 wordt ook daar niet uitgerekend.

## Wat dit niet is

- Geen juridische goedkeuring van de antwoorden: de set is niet menselijk
  gecontroleerd en de verwachte status is een gedragsverwachting.
- Geen retrieval-meting: ieder item kreeg acht bronnen; de fouten hierboven komen
  uit generatie en verificatie, niet uit het ophalen.
- Retrieval was bij deze items wel toereikend. `mode=hybrid` gaf het juiste artikel
  in de top 8 voor A01 (BWBR0005290 art. 634), A02 (art. 652), A06 (BWBR0013008
  art. 3:1), A08 (BWBR0004045 art. 42), B02 (BWBR0002638 art. 15) en H01
  (BWBR0002638 art. 8). Het model koos of parafraseerde daar verkeerd.
- E01 is een retrievalfout, geen modelfout: met peildatum 2019-06-01 leverde de
  hybride zoekactie alleen Besluit Wahv-artikelen op en geen enkel relevant artikel.
  Elk model antwoordt dan terecht ontwijkend.

## Randbevindingen buiten het model

- De verifier haalt ook _juiste_ berekeningen weg die de gebruiker zelf aanleverde:
  `unsupported measurements 2400 €` (B02), `21 jaar` (H01) en `8 %` (G01, uit de vraag).
  Het model wordt gestraft voor het herhalen van een premisse uit de vraag.
- `mode=cloud` krijgt geen gespreksgeschiedenis mee (`chat.py`), dus follow-upvragen
  kunnen niet op het vorige antwoord voortbouwen. Dat is een productbeperking, geen
  modelfout.
- Er is geen tokenmeting per antwoord, dus kosten per vraag zijn niet direct gemeten.
