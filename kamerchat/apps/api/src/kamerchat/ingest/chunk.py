"""Chunking van een geparseerd verslag naar embedbare stukken.

De chunk-eenheid is één spreekbeurt (of agendapunt-inleiding), niet één zin.
Lange spreekbeurten splitsen op zinsgrenzen met overlap; korte units plakken we
aan de volgende (of anders de vorige) unit van dezelfde spreker. Twee sprekers
in één chunk kan niet: dan klopt de attributie niet meer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from kamerchat.ingest.parse import ParsedVerslag, SpeechUnit, UnitSoort

_ZINSGRENS = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    """Eén chunk met alle bronmetadata die een citaat nodig heeft."""

    chunk_index: int
    soort: UnitSoort
    tekst: str
    spreker_id: UUID | None
    spreker_naam: str | None
    spreker_fractie: str | None
    spreker_functie: str | None
    is_voorzitter: bool
    activiteit_soort: str | None
    agendapunt_titel: str | None
    agendapunt_onderwerp: str | None
    parlisid: str | None
    tijd_begin: datetime | None
    tijd_eind: datetime | None


def chunk_verslag(
    parsed: ParsedVerslag,
    *,
    max_woorden: int = 350,
    overlap: int = 60,
    min_woorden: int = 25,
) -> tuple[ChunkDraft, ...]:
    """Hak een geparseerd verslag in chunks en nummer ze vanaf 0.

    - units boven ``max_woorden`` splitsen op zinsgrenzen, met ``overlap``
      woorden terug in de volgende chunk;
    - units onder ``min_woorden`` gaan naar de volgende unit van dezelfde
      spreker, anders naar de vorige, anders vervallen ze;
    - een verslag zonder units levert een lege tuple op.
    """
    if max_woorden < 1:
        raise ValueError(f"max_woorden moet minstens 1 zijn, niet {max_woorden}")
    if not 0 <= overlap < max_woorden:
        raise ValueError(f"overlap moet tussen 0 en {max_woorden} liggen, niet {overlap}")
    if min_woorden < 0:
        raise ValueError(f"min_woorden mag niet negatief zijn, niet {min_woorden}")

    units = [unit for unit in parsed.units if unit.tekst.split()]
    samengevoegd = _voeg_korte_units_samen(units, min_woorden=min_woorden)

    drafts: list[ChunkDraft] = []
    for unit in samengevoegd:
        for stuk in _splits_tekst(unit.tekst, max_woorden=max_woorden, overlap=overlap):
            drafts.append(_draft(len(drafts), unit, stuk))
    return tuple(drafts)


def _woorden(tekst: str) -> int:
    return len(tekst.split())


def _tijd(moment: datetime) -> float:
    """Sorteersleutel die bewuste en onbewuste datetimes mengbaar maakt."""
    return moment.timestamp()


def _spreker_sleutel(unit: SpeechUnit) -> tuple[str, str]:
    """Identiteit van de spreker; units zonder spreker groeperen per agendapunt."""
    if unit.spreker_id is not None:
        return ("spreker", str(unit.spreker_id))
    if unit.spreker_naam:
        return ("spreker", unit.spreker_naam.casefold())
    return (unit.soort, (unit.agendapunt_titel or "").casefold())


def _zelfde_spreker(een: SpeechUnit, ander: SpeechUnit) -> bool:
    return een.soort == ander.soort and _spreker_sleutel(een) == _spreker_sleutel(ander)


def _voeg_toe(doel: SpeechUnit, toevoeging: SpeechUnit, *, ervoor: bool) -> SpeechUnit:
    """Plak ``toevoeging`` voor of achter ``doel``; ``doel`` levert de metadata."""
    tekst = f"{toevoeging.tekst} {doel.tekst}" if ervoor else f"{doel.tekst} {toevoeging.tekst}"
    beginnen = [tijd for tijd in (doel.tijd_begin, toevoeging.tijd_begin) if tijd is not None]
    einden = [tijd for tijd in (doel.tijd_eind, toevoeging.tijd_eind) if tijd is not None]
    return replace(
        doel,
        tekst=tekst.strip(),
        tijd_begin=min(beginnen, key=_tijd) if beginnen else None,
        tijd_eind=max(einden, key=_tijd) if einden else None,
    )


def _voeg_korte_units_samen(units: list[SpeechUnit], *, min_woorden: int) -> list[SpeechUnit]:
    """Plak units onder ``min_woorden`` aan een buurunit van dezelfde spreker."""
    resultaat = list(units)
    opgeslokt = [False] * len(units)

    for index in range(len(units)):
        huidig = resultaat[index]
        if opgeslokt[index] or _woorden(huidig.tekst) >= min_woorden:
            continue

        volgende = next(
            (
                ander
                for ander in range(index + 1, len(units))
                if not opgeslokt[ander] and _zelfde_spreker(huidig, resultaat[ander])
            ),
            None,
        )
        if volgende is not None:
            resultaat[volgende] = _voeg_toe(resultaat[volgende], huidig, ervoor=True)
            opgeslokt[index] = True
            continue

        vorige = next(
            (
                ander
                for ander in range(index - 1, -1, -1)
                if not opgeslokt[ander] and _zelfde_spreker(huidig, resultaat[ander])
            ),
            None,
        )
        if vorige is not None:
            resultaat[vorige] = _voeg_toe(resultaat[vorige], huidig, ervoor=False)
        opgeslokt[index] = True

    return [unit for index, unit in enumerate(resultaat) if not opgeslokt[index]]


def _splits_tekst(tekst: str, *, max_woorden: int, overlap: int) -> list[str]:
    """Splits op zinsgrenzen in stukken van hoogstens ``max_woorden`` woorden.

    Past een enkele zin niet, dan knippen we hem op woordgrenzen: nooit midden in
    een woord. Elk vervolgstuk begint met de laatste ``overlap`` woorden van het
    stuk ervoor.
    """
    brokken: list[list[str]] = []
    huidig: list[str] = []

    for zin in _ZINSGRENS.split(tekst):
        woorden = zin.split()
        if not woorden:
            continue
        if len(woorden) > max_woorden:
            if huidig:
                brokken.append(huidig)
                huidig = []
            while len(woorden) > max_woorden:
                brokken.append(woorden[:max_woorden])
                woorden = woorden[max_woorden:]
            huidig = woorden
            continue
        if len(huidig) + len(woorden) > max_woorden:
            brokken.append(huidig)
            huidig = []
        huidig = [*huidig, *woorden]
    if huidig:
        brokken.append(huidig)

    resultaat: list[str] = []
    vorige: list[str] | None = None
    for brok in brokken:
        inhoud = brok if vorige is None or overlap == 0 else [*vorige[-overlap:], *brok]
        resultaat.append(" ".join(inhoud))
        vorige = brok
    return resultaat


def _draft(index: int, unit: SpeechUnit, tekst: str) -> ChunkDraft:
    """Bouw één chunk met de metadata van de unit waar hij uit komt."""
    return ChunkDraft(
        chunk_index=index,
        soort=unit.soort,
        tekst=tekst,
        spreker_id=unit.spreker_id,
        spreker_naam=unit.spreker_naam,
        spreker_fractie=unit.spreker_fractie,
        spreker_functie=unit.spreker_functie,
        is_voorzitter=unit.is_voorzitter,
        activiteit_soort=unit.activiteit_soort,
        agendapunt_titel=unit.agendapunt_titel,
        agendapunt_onderwerp=unit.agendapunt_onderwerp,
        parlisid=unit.parlisid,
        tijd_begin=unit.tijd_begin,
        tijd_eind=unit.tijd_eind,
    )


__all__ = ["ChunkDraft", "chunk_verslag"]
