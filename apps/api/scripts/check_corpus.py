"""Read-only checks on a locally ingested kern + bestuur corpus, without an LLM."""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path
from typing import get_args

from wetvia.answer import Activity, DocumentRequest, review_documents
from wetvia.bootstrap import open_retriever
from wetvia.retrieval import Retriever, SearchMode, lexical_query

# Regression checks of identifiers on the reviewed snapshot. No legal
# conclusions or gold-standard answer ratings are inferred from these checks.
_NAMED = [
    ("Wat staat er in artikel 82 van de Grondwet?", "BWBR0001840", "82"),
    (
        "Mag een lid op grond van artikel 9.21 RvOTK zelf een initiatiefwetsvoorstel indienen?",
        "BWBR0044975",
        "9.21",
    ),
    ("Wat zijn de eisen aan de gegevens in artikel 4:2 Awb?", "BWBR0005537", "4:2"),
    (
        "Welke aanvraagvereisten staan in artikel 7.3 van de Omgevingsregeling?",
        "BWBR0045528",
        "7.3",
    ),
    ("Wanneer is een dakkapel toegestaan volgens art. 2.29 Bbl?", "BWBR0041297", "2.29"),
    ("Hoeveel vakantiedagen krijg ik volgens artikel 7:634 BW?", "BWBR0005290", "634"),
    ("Kun je 7:652 BW over de proeftijd uitleggen?", "BWBR0005290", "652"),
    ("Wat regelt art. 6:162 BW?", "BWBR0005289", "162"),
    ("Wat regelt de Kieswet in artikel A 1?", "BWBR0004627", "A 1"),
    (
        "Voor wie geldt Aanwijzing 1.1 van de Aanwijzingen voor de regelgeving?",
        "BWBR0005730",
        "Aanwijzing 1.1",
    ),
    (
        "Wat is volgens artikel 6:7 van de Algemene wet bestuursrecht de termijn voor bezwaar?",
        "BWBR0005537",
        "6:7",
    ),
    ("Wat betekent artikel 4.1 Woo voor mijn verzoek om stukken?", "BWBR0045754", "4.1"),
    ("Wat zegt artikel 5.1 van de Omgevingswet over een vergunning?", "BWBR0037885", "5.1"),
    ("Is artikel 1 van de Grondwet ook op ondernemers van toepassing?", "BWBR0001840", "1"),
    ("Wat bepaalt artikel 5:50 van het Burgerlijk Wetboek over ramen?", "BWBR0005288", "50"),
    ("Kan je art. 3:310 BW in gewone taal uitleggen?", "BWBR0005291", "310"),
    ("Leg artikel 7a AOW uit", "BWBR0002221", "7a"),
    ("Artikel 7.17 Omgevingsregeling bouwtekening maatvoering", "BWBR0045528", "7.17"),
    ("Ik wil BWBR0044975 artikel 9.22 over advies bekijken", "BWBR0044975", "9.22"),
    ("Artikel 7.12 Omgevingsregeling", None, None),
]


async def check_named(reader: Retriever, as_of: date) -> list[str]:
    errors = []
    for query, law, number in _NAMED:
        hits = await reader.search(lexical_query(query), as_of, mode="fts")
        found = (
            (hits[0].source.metadata.bwb_id, hits[0].source.metadata.artikel)
            if hits
            else (None, None)
        )
        if found != (law, number):
            print("Afwijkende verwijzing", query, found)
            errors.append(query)
    print(f"Expliciete verwijzingen inclusief onthouding {len(_NAMED) - len(errors)}/{len(_NAMED)}")
    return errors


async def check_questions(reader: Retriever, path: Path, mode: SearchMode) -> None:
    """Diagnostic hit@8 by regulation + provision. Do not use for tau calibration."""
    hits = 0
    first = 0
    reciprocal = 0.0
    count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        row = json.loads(line)
        gold = {(r["bwb_id"], r["artikel"]) for r in row["gouden_bronnen"]}
        if not gold:
            continue
        count += 1
        ranked = await reader.search(
            lexical_query(row["vraag"]) if mode == "fts" else row["vraag"],
            date.fromisoformat(row["peildatum"]),
            8,
            mode=mode,
        )
        rank = next(
            (
                i
                for i, hit in enumerate(ranked, 1)
                if (hit.source.metadata.bwb_id, hit.source.metadata.artikel) in gold
            ),
            None,
        )
        hits += int(rank is not None)
        first += int(rank == 1)
        if rank:
            reciprocal += 1 / rank
        print(row["id"], rank or "-")
    if not count:
        raise ValueError("Geen vragen met een gecontroleerde bron voor deze vergelijking.")
    print(f"{mode} · hit@1 {first}/{count} · hit@8 {hits}/{count} · MRR@8 {reciprocal / count:.3f}")
    print("Diagnostiek van vindbaarheid, geen juridische kwaliteitsmeting.")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--peildatum", type=date.fromisoformat, default=date.today())
    parser.add_argument("--vragen", type=Path)
    parser.add_argument("--modus", choices=("fts", "vector", "hybrid"), default="fts")
    parser.add_argument("--verwijzingen", action="store_true", help="Voor de set van 13-12-2026.")
    args = parser.parse_args()
    errors = []
    async with open_retriever() as runtime:
        reader = runtime.retriever
        for activity in get_args(Activity.__value__):
            request = DocumentRequest(activiteit=activity, peildatum=args.peildatum)
            review = await review_documents(reader, request)
            result = review.selectie
            sources = {doc.chunk_id: doc.tekst for doc in result.bronnen}
            keys = [point.id for point in review.punten]
            print(activity, len(sources), len(keys), result.ontbrekende_artikelen)
            if (
                result.ontbrekende_artikelen
                or len(set(keys)) != len(keys)
                or not keys
                or any(item.citaat not in sources[item.bron_id] for item in review.punten)
                or review.volgende_stap != keys[0]
            ):
                errors.append(activity)
                continue
            request.bekeken = keys
            completed = await review_documents(reader, request)
            if completed.volgende_stap or not all(item.bekeken for item in completed.punten):
                errors.append(activity)
        for key, numbers in [
            ("BWBR0044975", ("9.21", "9.22", "9.23")),
            ("BWBR0001840", ("82",)),
            ("BWBR0005730", ("Aanwijzing 1.1",)),
            ("BWBR0004627", ("A 1",)),
        ]:
            docs = await reader.articles(key, numbers, args.peildatum)
            missing = set(numbers) - {doc.metadata.artikel for doc in docs}
            print(key, len(docs), sorted(missing))
            if missing:
                errors.append(key)
        if args.verwijzingen:
            errors.extend(await check_named(reader, args.peildatum))
        if args.vragen:
            await check_questions(reader, args.vragen, args.modus)
    if errors:
        raise SystemExit(f"Mislukte controles op {args.peildatum}: {', '.join(errors)}")


if __name__ == "__main__":
    asyncio.run(main())
