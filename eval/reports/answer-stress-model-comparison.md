# Modelvergelijking op de antwoord-stresstest

Datum: 2026-12-14. Uitvoer per model: `compare-*.json` en `compare-*.md` in deze
map; de productmeting van het gekozen model staat in
`answer-stress-deepseek-v4-1-flash-1017.{md,json}`.

## Opzet

- 22 vragen uit `eval/data/answer-stress-v0.jsonl`, dezelfde set als de eerste
  stresstest van 2026-12-11.
- Elk model draait door dezelfde `AnswerPipeline` als `bootstrap` samenstelt:
  dezelfde prompt, hetzelfde `AnswerV1`-schema, dezelfde citatieverifier en
  `require_quotes=True`.
- Iedere vraag krijgt voor ieder model exact dezelfde bronnen: de retriever wordt
  per vraag vastgelegd en herhaalt het resultaat voor de volgende modellen.
- Transport: de reasoning-modellen op de Mistral API (`zai-glm-*`,
  `deepseek-*`) geven `content` als lijst met `thinking`- en `text`-onderdelen.
  Het vergelijkingsscript leest de `text`-onderdelen; de productadapters lezen
  alleen strings. Dat verschil is per model een van de bevindingen.
- Prijzen uit `docs.mistral.ai/inference/pricing` (USD per miljoen tokens). De
  kostenkolom is de gemeten som van prompt- en outputtokens van de hele run.

## Uitslag

| model                                                    | beantwoord | onzeker | buiten scope | harde fouten | dekking gem. | latentie gem. | reasoningtok. | kosten/22 vr.           |
| -------------------------------------------------------- | ---------- | ------- | ------------ | ------------ | ------------ | ------------- | ------------- | ----------------------- |
| **deepseek-v4-1-flash-1017** (met labelherstel)          | **6**      | 11      | 5            | 5            | 84%          | 4,0 s         | 0             | $0,038                  |
| deepseek-v4-1-flash-1017 (zoals de adapter het nu leest) | 0          | 18      | 4            | 9            | 91%          | 5,6 s         | 0             | $0,065                  |
| zai-glm-5-4                                              | 3          | 14      | 4            | 7            | 77%          | 51 s          | 72.974        | $0,48                   |
| zai-glm-5-3-flash                                        | 2          | 14      | 3            | 11           | 71%          | 37 s          | 139.378       | $0,087                  |
| zai-glm-5-3 (= zai-glm-5, zai-glm-latest)                | 0          | 10      | 6            | 12           | 82%          | 56 s          | 213.516       | $1,08                   |
| ministral-3b-latest (goedkoopste model)                  | 0          | 14–15   | 7–8          | 9–10         | 64%          | 3 s           | 0             | $0,009                  |
| mistral-medium-latest (huidige standaard)                | 2          | 14      | 6            | 8            | 72%          | 3,7 s         | 0             | prijs niet gepubliceerd |

`glm-5-latest` is op verzoek gestopt voordat de run klaar was; de documentatie
noemt `zai-glm-5` en `zai-glm-latest` aliassen van `zai-glm-5-3`, dat hierboven
staat. `glm-5-latest-short` is dezelfde alias met een kortere context en is niet
apart gemeten.

## Wat er misgaat, per model

### DeepSeek V4.1 Flash

- **Structured output-schema wordt geweigerd.** De API antwoordt met HTTP 400,
  `"The selected model does not support this structured-output schema."`
  (`code 3211`). Elke call valt dus terug op `json_object` met het schema in de
  systeeminstructie.
- **Citaatlabels zonder haken.** Het model schrijft `"bron_ids": ["3"]` waar het
  schema `["[3]"]` eist. Zonder herstel faalt de validatie op 15 van de 22 vragen
  en meldt de API "Het model gaf geen controleerbaar antwoord" met
  `verifier_notes: ["structured answer failed validation after retry"]`.
  Na het herstel antwoordt hetzelfde model op 6 vragen, met 84% brondekking.
  Daarom staat sinds deze meting in `wetvia.llm.adapters.openai_compat` een
  herstelstap: `"3"` wordt `"[3]"` als dat label in het schema bestaat, en een
  onbekend label blijft een validatiefout.
- **Inhoud is sterk.** WW-duur (een maand per jaar, maximaal tien jaar, daarna
  een halve maand), opzegtermijn bij tien jaar dienstverband en het
  vakantiedagenminimum worden letterlijk uit de bron geciteerd. De punten die de
  verifier wegneemt, zijn meestal berekeningen met een getal uit de vraag
  (`10 jaar`, `2.400 euro`).

### GLM 5.3 Flash

- **Onbruikbaar via de productadapters.** `content` is een lijst met een
  `thinking`-onderdeel en (soms) een `text`-onderdeel. De adapter doet
  `content if isinstance(content, str) else ""`, dus er komt een lege tekst uit en
  de API antwoordt met hetzelfde "geen controleerbaar antwoord". Twee van de 22
  vragen leveren inhoudelijk goede antwoorden op (vakantiebijslag, minimumloon)
  zodra je de `text`-onderdelen leest.
- **Drie vragen liepen vast op de tokengrens.** `finish_reason=length` met alleen
  thinking bij 16.000 tokens (o.a. de promptinjectie en de lange huurvraag).
- **Veel verifier-verliezen.** Bij 9 vragen haalt de verifier punten weg, meestal
  met "invalid or missing source quote": het model citeert dan niet letterlijk.

### GLM 5.3

- **Duurste run van de set: $1,08 voor 22 vragen** (213.516 reasoning-tokens,
  56 s per vraag) en **nul** beantwoorde vragen. Alles wat het model goed had,
  sneuvelt in de verifier of wordt `onzeker` verklaard.
- Tijdens de eerste, afgebroken run koos het model bij de vakantiedagenvraag
  `buiten_scope`, terwijl de BW-tekst in de bronnen stond.

### GLM 5.4

- **Beste antwoorden van de Chinese set**: 3 beantwoord met 77% dekking, correcte
  opzegtermijn (art. 7:672 BW, met letterlijke citaten), Opiumwet-ontheffingen bij
  hennep en de 108%-regel voor vakantiebijslag.
- **Traag en duur:** 51 s per vraag, $0,48 per 22 vragen (13x DeepSeek).
- Eén vraag (de lange huurvraag) liep 183 s en eindigde op de tokengrens.

### Ministral 3B

- **Nul beantwoorde vragen** met `require_quotes=True`, in beide standen. Zonder
  de quote-eis haalde dit model in de eerste stresstest nog 6 van de 22.
- Kiest vaak `buiten_scope`, ook voor de Opiumwet-vraag.

### Mistral Medium (i.p.v. de eerdere 8 van 22 nu 2 van 22)

- De nieuwe quote-eis kost dit model 3 antwoorden ("invalid or missing source
  quote" bij opzegtermijn, AOW en rekenen). Ook de metingcontrole haalt geldige
  punten weg (`unsupported measurements 10 jaar`).

## Conclusie

- **DeepSeek V4.1 Flash is de beste keuze**: 6 van 22 beantwoord, 84% dekking,
  4 s latentie en $0,038 per 22 vragen (circa $0,0017 per vraag). Het is het enige
  model dat de gestelde vragen inhoudelijk goed beantwoordt én betaalbaar blijft.
- **GLM 5.4 is het beste Chinese model qua inhoud**, maar 13x duurder, 12x trager
  en het levert minder antwoorden op.
- **GLM 5.3 en GLM 5.3 Flash vallen af**: duur (5.3) of traag/blijft steken op de
  tokengrens (Flash), en beide zijn zonder adapterwerk helemaal onbruikbaar.
- **Ministral 3B valt af**: nul antwoorden zolang de quote-eis aanstaat.
- **De grootste kwaliteitswinst zit niet in de modelkeuze maar in de pipeline.**
  Met `require_quotes=True` haalt zelfs Mistral Medium maar 2 van 22. De
  verifier verwijdert daarnaast correcte berekeningen en herhaalde
  vraaggegevens (`10 jaar`, `2.400 euro`, `21 jaar`). Wie de antwoordgraad wil
  verhogen, moet daar eerst kijken.

## Reproduceren

```bash
# per model, in één proces met dezelfde bronnen per vraag
uv run python eval/compare_models.py --dataset eval/data/answer-stress-v0.jsonl \
  --models deepseek-v4-1-flash-1017 --concurrency 1 --timeout 300

# alle Chinese modellen plus de twee ijkpunten
uv run python eval/compare_models.py --dataset eval/data/answer-stress-v0.jsonl \
  --include-reference --concurrency 3 --timeout 300

# productmeting via de echte SSE-route
cd apps/api && uv run uvicorn wetvia.bootstrap:app --host 127.0.0.1 --port 8066
uv run python eval/stress_answers.py --dataset eval/data/answer-stress-v0.jsonl \
  --base-url http://127.0.0.1:8066 --model-label deepseek-v4-1-flash-1017
```

## Beperkingen

- De set is niet juridisch gecontroleerd. `verwachte_status` is een
  gedragsverwachting, geen juridisch oordeel; de scores zeggen niets over
  juridische juistheid van losse antwoorden.
- Een run per model. De eerste stresstest van 2026-12-11 liep op de pipeline
  zonder `require_quotes` en is niet één-op-één vergelijkbaar.
- De kostenkolom is een schatting uit gemeten tokens en gepubliceerde prijzen;
  voor `mistral-medium-latest` is geen prijs gepubliceerd.
