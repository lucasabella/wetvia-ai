"""Public Tweede Kamer registrations, distinct from KOOP publication dates."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from nl_wetten_ingest.kamer import KamerClient, PublicationError

_ENDPOINT = "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/Document"
_ZONE = ZoneInfo("Europe/Amsterdam")
_KINDS = ("Voorstel van wet", "Voorstel van wet (initiatiefvoorstel)")


@dataclass(frozen=True)
class Voorstel:
    documentnummer: str
    titel: str
    soort: str
    ontvangen: date
    registratie: str
    document: str
    kamerstuk: str | None
    dossiernummer: str | None


@dataclass(frozen=True)
class VoorstellenPagina:
    vanaf: date
    tot_en_met: date
    opgehaald_op: datetime
    voorstellen: list[Voorstel]
    volgende_offset: int | None
    overgeslagen: int
    alleen_initiatief: bool


def _record(row: object, start: date, end: date) -> Voorstel | None:
    if not isinstance(row, dict):
        return None
    nummer = row.get("DocumentNummer")
    title = row.get("Titel")
    kind = row.get("Soort")
    if (
        row.get("Kamer") != 2
        or row.get("Verwijderd") is not False
        or kind not in _KINDS
        or not isinstance(nummer, str)
        or not re.fullmatch(r"[0-9]{4}D[0-9]{5,6}", nummer)
        or not isinstance(title, str)
        or not title.strip()
    ):
        return None
    try:
        uid = UUID(str(row.get("Id")))
        received = datetime.fromisoformat(str(row.get("DatumOntvangst")))
        if received.tzinfo is None:
            return None
        day = received.astimezone(_ZONE).date()
    except (ValueError, OverflowError):
        return None
    if not start <= day <= end:
        return None
    dossiers = row.get("Kamerstukdossier")
    index = row.get("Volgnummer")
    kst = None
    case = None
    if isinstance(dossiers, list) and len(dossiers) == 1 and isinstance(dossiers[0], dict):
        dossier = dossiers[0]
        number = dossier.get("Nummer")
        if (
            dossier.get("Verwijderd") is False
            and dossier.get("Kamer") == "Tweede Kamer"
            and isinstance(number, int)
            and 10000 <= number <= 99999
        ):
            suffix = dossier.get("Toevoeging")
            if suffix in (None, ""):
                case = str(number)
                if type(index) is int and 1 <= index <= 9999:
                    kst = f"kst-{number}-{index}"
            elif isinstance(suffix, str) and re.fullmatch(r"[A-Z]{1,8}|\(R[0-9]{1,6}\)", suffix):
                case = f"{number} {suffix}"
    url = f"{_ENDPOINT}({uid})"
    return Voorstel(nummer, " ".join(title.split()), kind, day, url, url + "/resource", kst, case)


async def voorstellen(
    client: KamerClient,
    start: date,
    end: date,
    *,
    offset: int = 0,
    limit: int = 25,
    initiatives_only: bool = False,
) -> VoorstellenPagina:
    """One bounded page, ordered by receipt, with a lookahead and no user text."""
    if not date(1900, 1, 1) <= start <= end < date.max or (end - start).days > 365:
        raise ValueError("Kies een periode van maximaal 366 dagen.")
    if not 1 <= limit <= 50 or not 0 <= offset <= 10000:
        raise ValueError("Ongeldige pagina.")

    def midnight(day: date) -> str:
        return (
            datetime.combine(day, time.min, _ZONE)
            .astimezone(UTC)
            .isoformat()
            .replace("+00:00", "Z")
        )

    kinds = _KINDS[1:] if initiatives_only else _KINDS
    condition = " or ".join(f"Soort eq '{kind}'" for kind in kinds)
    params = {
        "$filter": f"Kamer eq 2 and Verwijderd eq false and ({condition}) "
        f"and DatumOntvangst ge {midnight(start)} "
        f"and DatumOntvangst lt {midnight(end + timedelta(days=1))}",
        "$orderby": "DatumOntvangst desc,DocumentNummer desc",
        "$expand": "Kamerstukdossier",
        "$top": str(limit + 1),
        "$skip": str(offset),
    }
    try:
        data = json.loads(await client._bytes(_ENDPOINT, params))
    except (ValueError, RecursionError) as exc:
        raise PublicationError from exc
    if not isinstance(data, dict) or not isinstance(data.get("value"), list) or "error" in data:
        raise PublicationError
    rows = data["value"]
    records: dict[str, Voorstel] = {}
    for row in rows[:limit]:
        record = _record(row, start, end)
        if record and record.soort in kinds:
            records.setdefault(record.documentnummer, record)
    consumed = min(limit, len(rows))
    more = len(rows) > limit or bool(data.get("@odata.nextLink"))
    if more and (not consumed or offset + consumed > 10000):
        raise PublicationError
    return VoorstellenPagina(
        start,
        end,
        datetime.now(UTC),
        list(records.values()),
        offset + consumed if more else None,
        consumed - len(records),
        initiatives_only,
    )
