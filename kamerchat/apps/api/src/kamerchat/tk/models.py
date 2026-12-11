"""Domeinmodellen voor de TK Open Data-bron: de entiteit ``Verslag``.

Eén vergadering heeft in de bron meerdere ``Verslag``-records (Casco,
Ongecorrigeerd, Gecorrigeerd). :func:`kies_publicatie` kiest daar de beste uit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class VerslagMeta:
    """Metadata van één ``Verslag``-record, inclusief de uitgeklapte vergadering.

    ``Verslag`` heeft zelf geen datum; ``datum`` en de vergaderingvelden komen
    uit ``$expand=Vergadering``. Ontbreekt die uitbreiding, dan blijven ze leeg.
    """

    id: UUID
    vergadering_id: UUID
    publicatiestatus: str
    publicatie_soort: str
    content_type: str
    content_length: int
    api_gewijzigd_op: datetime
    datum: date | None = None
    vergadering_soort: str | None = None
    titel: str | None = None
    vergaderjaar: str | None = None


#: Hoe hoger de rang, hoe bruikbaarder het verslag. Onbekende statussen wegen 0.
PUBLICATIE_RANG: dict[str, int] = {
    "Gecorrigeerd": 3,
    "Casco": 2,
    "Ongecorrigeerd": 1,
}


def _rang(meta: VerslagMeta) -> int:
    """Rang van de publicatiestatus; onbekend of leeg telt als 0."""
    return PUBLICATIE_RANG.get(meta.publicatiestatus, 0)


def _sorteersleutel(meta: VerslagMeta) -> tuple[int, float]:
    """Rang plus tijdstip, als één vergelijkbare sleutel.

    ``timestamp()`` maakt bewuste en onbewuste datetimes onderling vergelijkbaar;
    twee aware datetimes uit de API verschillen daarna niet van hun UTC-waarde.
    """
    return (_rang(meta), meta.api_gewijzigd_op.timestamp())


def kies_publicatie(metas: Sequence[VerslagMeta]) -> VerslagMeta | None:
    """Kies het beste verslag: hoogste rang, bij gelijke rang de laatste wijziging.

    Geef de records van **één** ``vergadering_id`` mee; groepeer dus eerst op
    ``VerslagMeta.vergadering_id``. Zit er toch meer dan één vergadering in de
    reeks, dan wint de beste over alle records samen.

    Retourneert alleen ``None`` bij een lege reeks; een record met een onbekende
    status telt als rang 0 en verliest dus van elk bekend publicatiestadium.
    """
    beste: VerslagMeta | None = None
    for meta in metas:
        if beste is None or _sorteersleutel(meta) > _sorteersleutel(beste):
            beste = meta
    return beste


__all__ = ["PUBLICATIE_RANG", "VerslagMeta", "kies_publicatie"]
