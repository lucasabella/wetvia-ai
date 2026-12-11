# Fixtures: echte verslagen uit het Tweede Kamer Gegevensmagazijn

Beide bestanden zijn ongewijzigd gedownload via
`GET {basis}/Verslag(<Id>)/resource`, met als basis
`https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0`. Ze bevatten de
UTF-8-BOM die de API meestuurt; de parser stript die.

| Bestand | Verslag-Id | Vergadering | Datum | Soort | Status | Bytes |
|---|---|---|---|---|---|---|
| `verslag_plenair_2023-12-19.xml` | `67661bde-eba0-4290-b462-c0b0d5d95867` | 26e vergadering | 2023-12-19 | Plenair | Eindpublicatie / Gecorrigeerd | 925.449 |
| `verslag_commissie_2024-01-30.xml` | `c4a5ebf4-0bd0-46d3-a887-8b364ffe642a` | Raad Buitenlandse Zaken (Gymnich) d.d. 2-3 februari 2024 | 2024-01-30 | Commissie | Eindpublicatie / Gecorrigeerd | 191.789 |

`verslag_plenair_2023-12-19.xml` is bewust groot (> 800 KB): 203 spreekbeurten,
3 agendapunt-inleidingen en 239 interrupties. `verslag_commissie_2024-01-30.xml`
is klein (< 200 KB) en gebruikt de *andere* vorm van het `fractie`-element
(`<fractie><naam>D66</naam></fractie>` in plaats van `<fractie>D66</fractie>`),
dus samen dekken ze beide vormen uit de bron.

De bestanden zijn eigendom van de Tweede Kamer en vallen onder de condities van
de TK Open Data API; ze staan hier alleen als testmateriaal.
