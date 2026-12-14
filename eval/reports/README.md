# eval/reports

`bench-template.md` is het lege modelbenchmark-sjabloon. `bench-<datum>.md` is
uitvoer van `eval/bench_models.py`. `retrieval-<UTC-timestamp>.md` en `.json` zijn
uitvoer van `eval/run.py retrieval` met de dataset-hash en per-item auditdata.
Commit geen conceptscore als Wetvia-kwaliteit; issue #13 moet eerst de gouden
bronnen menselijk controleren.

`answer-stress-<model>.md` en `.json` zijn uitvoer van `eval/stress_answers.py`
tegen een draaiende API. Ze meten gedrag van één model op een stressset, niet de
kwaliteit van Wetvia: de set is niet menselijk gecontroleerd. `answer-stress-findings.md`
vat de vergelijking tussen modellen samen.

`compare-<model>.json` en `.md` zijn per-model runs van
`eval/compare_models.py` op dezelfde stressset en dezelfde bronnen.
`answer-stress-model-comparison.md` vat die vergelijking samen, met prijzen,
tokenverbruik en de faalwijze per model. `answer-stress-deepseek-v4-1-flash-1017.*`
is de productmeting via de echte SSE-route met het gekozen cloudmodel.
