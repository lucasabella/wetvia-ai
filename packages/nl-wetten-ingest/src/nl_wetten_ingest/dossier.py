"""Build a dated, evidence-linked view of one Tweede Kamer legislative dossier."""

import asyncio
import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal
from uuid import UUID

from nl_wetten_ingest.kamer import (
    _ID,
    _PUBLICATIONS,
    _SRU,
    KamerClient,
    Publication,
    PublicationError,
    _body,
    _records,
)

_ODATA = "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0"
_EXPAND = (
    "Document($select=Volgnummer,Soort,Kamer,Verwijderd;"
    "$expand=Kamerstukdossier($select=Nummer,Toevoeging,Verwijderd)),"
    "VervangenVanuit($select=Nummer),"
    "Agendapunt($select=Id,Verwijderd;$expand=Activiteit("
    "$select=Id,Nummer,Soort,Onderwerp,Datum,Status,Kamer,Besloten,Verwijderd)),"
    "Besluit($select=Id,Agendapunt_Id,StemmingsSoort,BesluitSoort,BesluitTekst,Status,Verwijderd)"
)
type Kind = Literal[
    "voorstel", "toelichting", "amendement", "wijziging", "wet", "debat", "stemming", "stuk"
]
type Row = dict[str, Any]


@dataclass(frozen=True)
class DossierNode:
    id: str
    soort: Kind
    titel: str
    datum: date | None
    url: str
    detail: str


@dataclass(frozen=True)
class DossierEdge:
    van: str
    naar: str
    verband: str
    bron: str


@dataclass(frozen=True)
class Dossier:
    nummer: str
    titel: str
    basis: str
    peildatum: date
    knopen: list[DossierNode]
    relaties: list[DossierEdge]
    meldingen: list[str]
    internet_gebruikt: bool = True


def _kind(publication: Publication) -> Kind:
    name = (publication.category or publication.kind).casefold()
    if "amendement" in name:
        return "amendement"
    if "nota van wijziging" in name:
        return "wijziging"
    if publication.kind.casefold().startswith("memorie van toelichting"):
        return "toelichting"
    if publication.is_bill:
        return "voorstel"
    return "stuk"


def _rows(record: Row, field: str) -> list[Row]:
    values = record.get(field)
    if not isinstance(values, list):
        raise PublicationError
    return [v for v in values if isinstance(v, dict) and v.get("Verwijderd") is False]


async def _cases(client: KamerClient, number: str) -> tuple[list[Row], bool]:
    raw = await client._bytes(
        f"{_ODATA}/Zaak",
        {
            "$filter": (
                "Verwijderd eq false and Kamerstukdossier/any(k:"
                f"k/Nummer eq {int(number)} and k/Verwijderd eq false and k/Toevoeging eq null)"
                " and (Soort eq 'Wetgeving' or Soort eq 'Amendement' "
                "or Soort eq 'Nota van wijziging')"
            ),
            "$select": "Id,Nummer,Soort,Volgnummer,Onderwerp,Verwijderd",
            "$expand": _EXPAND,
            "$orderby": "Volgnummer asc,Id asc",
            "$top": "101",
        },
    )
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise PublicationError from exc
    if not isinstance(data, dict):
        raise PublicationError
    cases = _rows(data, "value")
    return cases[:100], bool(data.get("@odata.nextLink") or len(cases) > 100)


async def _publications(
    client: KamerClient,
    number: str,
    selected: str,
    day: date,
) -> tuple[dict[str, Publication], bool]:
    root = await client._read(
        _SRU,
        {
            "operation": "searchRetrieve",
            "version": "2.0",
            "maximumRecords": "100",
            "query": (
                "c.product-area==officielepublicaties AND "
                f'c.content-area=="officielepublicaties/kst/{number}" '
                "sortBy dt.date/sort.descending"
            ),
        },
    )
    count = root.findtext("{*}numberOfRecords") or ""
    if not count.isdecimal():
        raise PublicationError
    limited = int(count) > len(root.findall(".//{*}originalData"))
    records = _records(root, day)
    if limited:
        ids = {selected, f"kst-{number}-2", f"kst-{number}-3"}
        query = " OR ".join(f'dt.identifier=="{i}"' for i in sorted(ids))
        records.extend(await client._search(f"({query})", day))
    return {p.identifier: p for p in records if p.identifier.startswith(f"kst-{number}-")}, limited


def _case_target(case: Row, number: str, nodes: dict[str, DossierNode]) -> str | None:
    expected = {
        "Wetgeving": "voorstel",
        "Amendement": "amendement",
        "Nota van wijziging": "wijziging",
    }
    matches = set()
    for doc in _rows(case, "Document"):
        if doc.get("Kamer") != 2 or not any(
            d.get("Nummer") == int(number) and not d.get("Toevoeging")
            for d in _rows(doc, "Kamerstukdossier")
        ):
            continue
        key = f"kst-{number}-{doc.get('Volgnummer')}"
        if key in nodes and nodes[key].soort == expected.get(str(case.get("Soort"))):
            matches.add(key)
    return next(iter(matches)) if len(matches) == 1 else None


def _events(
    case: Row, target: str, day: date, nodes: dict[str, DossierNode], edges: set[DossierEdge]
) -> None:
    # Each decision belongs to a case. Several cases can share the same agenda item.
    for agenda in _rows(case, "Agendapunt"):
        activity = agenda.get("Activiteit")
        if not isinstance(activity, dict) or (
            activity.get("Status") != "Uitgevoerd"
            or activity.get("Kamer") != "Tweede Kamer"
            or activity.get("Besloten") is not False
            or activity.get("Verwijderd") is not False
        ):
            continue
        when = date.fromisoformat(str(activity["Datum"])[:10])
        if when > day:
            continue
        kind = str(activity["Soort"])
        if "debat" in kind.casefold():
            key = str(UUID(activity["Id"]))
            url = f"{_ODATA}/Activiteit({key})"
            nodes[key] = DossierNode(
                key, "debat", kind, when, url, str(activity["Onderwerp"])[:420]
            )
            edges.add(
                DossierEdge(
                    target,
                    key,
                    "besproken tijdens",
                    f"{_ODATA}/Agendapunt({UUID(agenda['Id'])})?$expand=Zaak,Activiteit",
                )
            )
        for decision in _rows(case, "Besluit"):
            if (
                not decision.get("StemmingsSoort")
                or decision.get("Status") != "Besluit"
                or not agenda.get("Id")
                or agenda["Id"] != decision.get("Agendapunt_Id")
                or not decision.get("BesluitSoort")
            ):
                continue
            key = str(UUID(decision["Id"]))
            url = f"{_ODATA}/Besluit({key})?$expand=Stemming,Zaak"
            title = str(decision["BesluitSoort"])
            detail = " ".join(str(decision.get("BesluitTekst") or "").split())[:400]
            nodes[key] = DossierNode(key, "stemming", title, when, url, detail)
            edges.add(DossierEdge(target, key, "uitslag Tweede Kamer", url))


async def _laws(
    client: KamerClient, basis: str, nodes: dict[str, DossierNode], edges: set[DossierEdge]
) -> None:
    root = await client._read(f"{_PUBLICATIONS}/{basis}.xml")
    _body(root, basis)
    for ref in root.iterfind("./kamerstuk/stuk//extref"):
        match = re.match(
            r"https?://wetten\.overheid\.nl/(BWBR[0-9]{7})(?:[/?#]|$)", ref.get("doc", "")
        )
        if not match:
            continue
        key = match[1]
        url = f"https://wetten.overheid.nl/{key}"
        label = " ".join("".join(ref.itertext()).split())[:120]
        nodes.setdefault(
            key,
            DossierNode(
                key,
                "wet",
                key,
                None,
                url,
                f"Verwijzing in de voorsteltekst: {label}. Controleer de geldende versie.",
            ),
        )
        edges.add(DossierEdge(basis, key, "verwijst naar", nodes[basis].url))


async def dossier(client: KamerClient, identifier: str, as_of: date) -> Dossier:
    match = _ID.fullmatch(identifier)
    if not match:
        raise ValueError("Invalid publication identifier")
    number = match[1]
    notes: list[str] = []
    publications, limited = await _publications(client, number, identifier, as_of)
    if identifier not in publications:
        raise LookupError("Publication missing at selected date")
    if limited:
        notes.append("De publicaties zijn beperkt tot de eerste 100 treffers en de basisstukken.")
    nodes: dict[str, DossierNode] = {}
    edges: set[DossierEdge] = set()
    for key, pub in publications.items():
        kind = _kind(pub)
        if kind != "stuk" or key == identifier:
            nodes[key] = DossierNode(key, kind, pub.kind, pub.published, pub.url, pub.title)
    proposals = [n.id for n in nodes.values() if n.soort == "voorstel"]
    basis = f"kst-{number}-2"
    if basis not in proposals:
        basis = proposals[0] if len(proposals) == 1 else identifier
    for node in nodes.values():
        if node.id != basis:
            edges.add(DossierEdge(basis, node.id, "zelfde dossier", node.url))
    if basis not in proposals:
        notes.append("Geen eenduidige voorsteltekst gevonden. Het gekozen stuk staat centraal.")

    async def procedure() -> None:
        try:
            cases, truncated = await _cases(client, number)
            if truncated:
                notes.append("De Tweede Kamer gaf een gedeeltelijke lijst van zaken terug.")
            targets = {c["Nummer"]: key for c in cases if (key := _case_target(c, number, nodes))}
            if not targets:
                notes.append("Geen Kamerzaken gekoppeld voor deze peildatum.")
            for case in cases:
                target = targets.get(case["Nummer"])
                if not target:
                    continue
                _events(case, target, as_of, nodes, edges)
                for previous in case.get("VervangenVanuit", []):
                    old = targets.get(previous["Nummer"])
                    if old and old != target:
                        edges.add(
                            DossierEdge(
                                target,
                                old,
                                "vervangt",
                                f"{_ODATA}/Zaak({UUID(case['Id'])})?$expand=VervangenVanuit",
                            )
                        )
        except (PublicationError, ValueError, TypeError, KeyError, AttributeError):
            notes.append("Kamergegevens onvolledig. Controleer de debatten en stemmingen apart.")

    async def laws() -> None:
        if basis in proposals:
            try:
                await _laws(client, basis, nodes, edges)
            except PublicationError:
                notes.append("Wetsverwijzingen konden niet worden opgehaald.")

    await asyncio.gather(procedure(), laws())
    return Dossier(
        number,
        publications[basis].title,
        basis,
        as_of,
        sorted(nodes.values(), key=lambda n: (n.datum or date.min, n.id)),
        sorted(edges, key=lambda e: (e.van, e.naar, e.verband)),
        sorted(notes),
    )
