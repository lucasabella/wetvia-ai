"""Build separate, compressed public datasets for the standalone browser client."""

import argparse
import asyncio
import gzip
import hashlib
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import get_args
from zipfile import ZipFile

from pydantic import TypeAdapter

from nl_wetten_ingest import KamerClient, Voorstel, voorstellen
from wetvia.answer import Activity, DocumentRequest, GuidanceRequest, guidance, review_documents
from wetvia.bootstrap import open_retriever
from wetvia.core import provision_aliases
from wetvia.retrieval import LocalArchive, ServiceArchive


def save(folder: Path, key: str, data: object) -> None:
    raw = json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":")).encode()
    (folder / f"{key}.gz").write_bytes(gzip.compress(raw, compresslevel=5, mtime=0))


async def registry(day: date, file: Path | None) -> list[Voorstel]:
    if file:
        rows = TypeAdapter(list[Voorstel]).validate_json(file.read_bytes())
    else:
        client = KamerClient()
        rows = []
        offset: int | None = 0
        while offset is not None:
            page = await voorstellen(
                client,
                day.replace(month=1, day=1),
                day,
                offset=offset,
                limit=50,
                initiatives_only=False,
            )
            if page.overgeslagen:
                raise ValueError("Onvolledige Kamerregistratie.")
            rows.extend(page.voorstellen)
            offset = page.volgende_offset
    if len({r.documentnummer for r in rows}) != len(rows) or any(
        not day.replace(month=1, day=1) <= r.ontvangen <= day
        or not r.document.startswith("https://gegevensmagazijn.tweedekamer.nl/")
        or not r.registratie.startswith("https://gegevensmagazijn.tweedekamer.nl/")
        for r in rows
    ):
        raise ValueError("Onverwachte Kamerregistratie.")
    return sorted(rows, key=lambda r: (r.ontvangen, r.documentnummer), reverse=True)


async def export(day: date, folder: Path, apv: Path, services: Path, bills: Path | None) -> None:
    folder.mkdir(exist_ok=True, parents=True)
    directory = LocalArchive(apv).directory()
    catalog = ServiceArchive(services)
    counters = catalog.directory()
    if (
        not directory.peildatum == counters.peildatum == day
        or directory.gemeenten != counters.gemeenten
    ):
        raise ValueError("Peildatums of gemeentelijsten verschillen.")
    rows = await registry(day, bills)
    print("Kamer", len(rows), flush=True)
    save(folder, "bills", [asdict(p) for p in rows])
    routes = {}
    for route in ["dakkapel", "omgevingsvergunning", "initiatiefwetsvoorstel"]:
        for outcome in ["onbekend", "aanvraag", "melding", "geen_aanvraag", "overleg"]:
            if route == "initiatiefwetsvoorstel" and outcome != "onbekend":
                continue
            request = GuidanceRequest.model_validate({"route": route, "uitkomst": outcome})
            routes[f"{route}/{outcome}"] = guidance(request).model_dump(mode="json")
    save(folder, "routes", routes)

    async with open_retriever() as runtime:
        reader = runtime.retriever
        sources = await reader.snapshot(day)
        titles = {d.metadata.bwb_id: d.metadata.regeling_titel for d in sources}
        if not titles or not all(
            d.metadata.status == "geldend"
            and d.metadata.bron_url.startswith("https://wetten.overheid.nl/")
            for d in sources
        ):
            raise ValueError("Onverwachte landelijke bron.")
        ids = {d.chunk_id: d.tekst for d in sources}
        print("BWB", len(titles), len(sources), flush=True)
        save(
            folder,
            "laws",
            [
                [
                    x.metadata.bwb_id,
                    x.metadata.artikel,
                    x.metadata.opschrift or "",
                    x.tekst,
                    x.metadata.bron_url,
                    x.metadata.lid or "",
                    x.metadata.onderdeel or "",
                    x.metadata.kop_pad,
                ]
                for x in sources
            ],
        )
        for activity in get_args(Activity.__value__):
            result = await review_documents(
                reader, DocumentRequest(activiteit=activity, peildatum=day)
            )
            if result.selectie.ontbrekende_artikelen or any(
                p.citaat not in ids[p.bron_id] for p in result.punten
            ):
                raise ValueError(f"Niet alle controlepunten bevestigd voor {activity}.")
            save(folder, "docs-" + activity, result.model_dump(mode="json"))

    with ZipFile(apv) as archive, ZipFile(services) as pages:
        manifest = json.loads(archive.read("index.json"))
        hashes = {x["identifier"]: x["sha256"] for x in manifest["regelingen"]}
        catalog_hashes = json.loads(pages.read("index.json"))["sha256"]
        for code in sorted(directory.gemeenten.values()):
            records = []
            for law in directory.regelingen:
                if law.code != code:
                    continue
                payload = archive.read(law.identifier + ".json")
                if hashlib.sha256(payload).hexdigest() != hashes[law.identifier]:
                    raise ValueError("Beschadigd CVDR-bestand.")
                records.append({"bron": asdict(law), "artikelen": json.loads(payload)})
            save(folder, code, records)
        for key, digest in catalog_hashes.items():
            raw = pages.read(key + ".json")
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("Beschadigd loketbestand.")
            save(folder, "services-" + key, json.loads(raw))
    save(
        folder,
        "index",
        {
            "day": day,
            "municipalities": directory.gemeenten,
            "titles": titles,
            "aliases": provision_aliases(),
            "services": counters.opgenomen,
            "localCount": sum(r.artikelen for r in directory.regelingen),
            "lawCount": len(sources),
            "billCount": len(rows),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--peildatum", required=True, type=date.fromisoformat)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--apv", required=True, type=Path)
    parser.add_argument("--loketten", required=True, type=Path)
    parser.add_argument(
        "--kamerbestand", type=Path, help="Bestaande gecontroleerde TK-export. Anders live ophalen."
    )
    args = parser.parse_args()
    asyncio.run(export(args.peildatum, args.output, args.apv, args.loketten, args.kamerbestand))
