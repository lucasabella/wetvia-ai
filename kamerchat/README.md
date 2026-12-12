# Kamerchat *(werknaam)*

Chatassistent over wat er in de Tweede Kamer is gezegd, met een citaat en een link naar het officiële verslag bij elk antwoord.

De [webapp](apps/web) en [API](apps/api) kunnen zelfstandig draaien. Via **Stel een vraag** op de [Wetvia-startpagina](../README.md) open je dezelfde chatinterface met een lokale selectie van twee vergaderverslagen. Zie [PLAN.md](PLAN.md) voor het oorspronkelijke ontwerp.

## In één alinea

De Tweede Kamer publiceert haar vergaderverslagen als gestructureerde XML via het [Open Data Portaal](https://opendata.tweedekamer.nl) (OData v4, `/Verslag` + `/resource`). Die XML bevat per spreekbeurt de spreker, de fractie, het agendapunt en een tijdstempel. Kamerchat haalt die verslagen op, knipt ze in spreekbeurten, indexeert ze hybride (Nederlandse full-text + pgvector, gefuseerd met RRF) en laat een LLM antwoorden dat uitsluitend uit die fragmenten put. Elk citaat wordt server-side gecontroleerd: staat de quote letterlijk in de bron, dan blijft hij staan, anders verdwijnt het.

## Cijfers (4 december 2026)

| | |
|---|---|
| Verslag-records | 23.926 |
| Unieke vergaderingen na dedupe | 7.663 (1.432 plenair, 6.231 commissie) |
| Periode | 2013 – heden |
| Geschatte corpus | ~260 mln woorden, ~750.000 chunks |

## Herkomst

De retrieval-, embedding-, answer- en eval-code is afgeleid van [wetvia-ai](https://github.com/lucasabella/wetvia-ai). De BWB-ingest en het juridische deel blijven daar.

## Licentie

Code AGPL-3.0, data CC0 (bron: Tweede Kamer Open Data Portaal).
