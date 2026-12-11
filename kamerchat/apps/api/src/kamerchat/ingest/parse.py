"""XML-parser voor VLOS-verslagen (``vlosCoreDocument``) van de Tweede Kamer.

De bron levert UTF-8 met BOM. Eén ``<activiteit>`` is een agendapunt; de
spreektekst zit per spreekbeurt in
``activiteit/activiteithoofd/activiteitdeel/activiteititem/woordvoerder/tekst``
en **niet** direct onder ``activiteitdeel``. Interrupties hangen onder de
``woordvoerder`` van degene die aan het woord is; die markeren we expliciet,
zodat een interruptie nooit stilzwijgend aan de hoofdspreker hangt.

Tijden staan in de bron zonder tijdzone (Nederlandse lokale tijd); we nemen ze
ongewijzigd over.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from uuid import UUID

NS = "http://www.tweedekamer.nl/ggm/vergaderverslag/v1.0"
"""Namespace van het vergaderverslag."""

UnitSoort = Literal["spreker", "agendapunt_inleiding"]
"""Soort unit: een spreekbeurt of de inleiding op een agendapunt."""

_BOM = b"\xef\xbb\xbf"
_WITTE_RUIMTE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class SpeechUnit:
    """Eén spreekbeurt of agendapunt-inleiding, klaar om te chunken."""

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


@dataclass(frozen=True, slots=True)
class ParsedVerslag:
    """Eén geparseerd verslag: vergaderinggegevens plus de units in leesvolgorde."""

    titel: str
    datum: date
    vergaderjaar: str | None
    zaal: str | None
    soort: str
    units: tuple[SpeechUnit, ...]


@dataclass(frozen=True, slots=True)
class _Spreker:
    """Tussenstap: de sprekervelden van één ``<spreker>``-element."""

    id: UUID | None
    naam: str | None
    fractie: str | None
    functie: str | None


def parse_verslag(xml: bytes) -> ParsedVerslag:
    """Parseer de XML-bytes van één verslag.

    Gooit :class:`ValueError` bij lege, ongeldige of datumloze documenten.
    """
    if xml.startswith(_BOM):
        xml = xml[len(_BOM) :]
    if not xml.strip():
        raise ValueError("leeg XML-document: er valt geen verslag te parsen")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as fout:
        raise ValueError(f"ongeldige XML: {fout}") from fout

    vergadering = _vind_vergadering(root)
    datum = _lees_datum(vergadering)
    titel = _tekst(vergadering.findtext(_tag("titel"))) or f"Vergadering {datum.isoformat()}"

    units: list[SpeechUnit] = []
    for activiteit in vergadering.findall(_tag("activiteit")):
        units.extend(_units_uit_activiteit(activiteit))

    return ParsedVerslag(
        titel=titel,
        datum=datum,
        vergaderjaar=_tekst(vergadering.findtext(_tag("vergaderjaar"))),
        zaal=_tekst(vergadering.findtext(_tag("zaal"))),
        soort=_tekst(vergadering.get("soort")) or "Onbekend",
        units=tuple(units),
    )


def _tag(naam: str) -> str:
    """Volledige Clark-notatie van een elementnaam in de verslag-namespace."""
    return f"{{{NS}}}{naam}"


def _normaliseer(tekst: str) -> str:
    """Whitespace normaliseren en onzichtbare tekens opruimen."""
    opgeschoond = (
        tekst.replace("\ufeff", "")
        .replace("\u00a0", " ")
        .replace("\u00ad", "")
        .replace("\u200b", "")
    )
    return _WITTE_RUIMTE.sub(" ", opgeschoond).strip()


def _tekst(waarde: str | None) -> str | None:
    """Normaliseren en leeg naar ``None``."""
    if waarde is None:
        return None
    tekst = _normaliseer(waarde)
    return tekst or None


def _uuid(waarde: str | None) -> UUID | None:
    """Object-id als UUID, of ``None`` als het ontbreekt of geen UUID is."""
    if not waarde:
        return None
    try:
        return UUID(waarde.strip())
    except ValueError:
        return None


def _datumtijd(waarde: str | None) -> datetime | None:
    """Tijdstempel uit de bron, ongewijzigd; ``None`` bij ontbreken of onleesbaar."""
    tekst = _tekst(waarde)
    if tekst is None:
        return None
    try:
        return datetime.fromisoformat(tekst)
    except ValueError:
        return None


def _is_waar(waarde: str | None) -> bool:
    """OData-boolean (``true``/``1``) als Python-bool."""
    return (waarde or "").strip().lower() in {"true", "1"}


def _vind_vergadering(root: ET.Element) -> ET.Element:
    """Zoek ``<vergadering>``, ook als de root zelf al de vergadering is."""
    if root.tag == _tag("vergadering"):
        return root
    vergadering = root.find(f".//{_tag('vergadering')}")
    if vergadering is None:
        raise ValueError("geen <vergadering> gevonden in het verslag")
    return vergadering


def _lees_datum(vergadering: ET.Element) -> date:
    """Datum van de vergadering; ontbreekt hij, dan is het verslag onbruikbaar."""
    ruw = _tekst(vergadering.findtext(_tag("datum")))
    if ruw is None:
        raise ValueError(
            "verslag zonder datum: <vergadering><datum> ontbreekt of is leeg; "
            "zonder datum is het verslag niet te plaatsen"
        )
    try:
        return datetime.fromisoformat(ruw).date()
    except ValueError as fout:
        raise ValueError(f"ongeldige datum in verslag: {ruw!r}") from fout


def _tekst_uit(element: ET.Element | None) -> str:
    """Alle tekst onder een ``<tekst>``: alineaitems in documentvolgorde.

    Zo meenemen we ook de ``<lijst>`` met wetsvoorstellen en de inline
    ``<nadruk>``, ``<dossiernummer>`` en ``<stuknummer>``.
    """
    if element is None:
        return ""
    stukken = [_normaliseer("".join(item.itertext())) for item in element.iter(_tag("alineaitem"))]
    tekst = " ".join(stuk for stuk in stukken if stuk)
    if tekst:
        return tekst
    return _normaliseer("".join(element.itertext()))


def _lees_fractie(spreker: ET.Element) -> str | None:
    """Fractie van de spreker.

    De bron kent twee vormen: ``<fractie>VVD</fractie>`` en
    ``<fractie objectid="..."><naam>VVD</naam><afkorting>VVD</afkorting></fractie>``.
    """
    fractie = spreker.find(_tag("fractie"))
    if fractie is None:
        return None
    return _tekst(fractie.findtext(_tag("naam"))) or _tekst(fractie.text)


def _lees_spreker(element: ET.Element | None) -> _Spreker:
    """Spreker uit ``<spreker>``; ``weergavenaam`` heeft voorkeur boven voornaam + achternaam."""
    if element is None:
        return _Spreker(id=None, naam=None, fractie=None, functie=None)
    naam = _tekst(element.findtext(_tag("weergavenaam")))
    if naam is None:
        voornaam = _tekst(element.findtext(_tag("voornaam")))
        achternaam = _tekst(element.findtext(_tag("achternaam")))
        naam = " ".join(deel for deel in (voornaam, achternaam) if deel) or _tekst(
            element.findtext(_tag("verslagnaam"))
        )
    return _Spreker(
        id=_uuid(element.get("objectid")),
        naam=naam or None,
        fractie=_lees_fractie(element),
        functie=_tekst(element.findtext(_tag("functie"))),
    )


def _interruptie_regel(interrumpant: ET.Element) -> str:
    """Eén interruptie als ``[interruptie: Naam (Fractie)] tekst``."""
    tekst = _tekst_uit(interrumpant.find(_tag("tekst")))
    if not tekst:
        return ""
    spreker = _lees_spreker(interrumpant.find(_tag("spreker")))
    if spreker.naam and spreker.fractie:
        label = f"{spreker.naam} ({spreker.fractie})"
    else:
        label = spreker.naam or "onbekende spreker"
    return f"[interruptie: {label}] {tekst}"


def _units_uit_activiteit(activiteit: ET.Element) -> list[SpeechUnit]:
    """Alle units van één agendapunt: eerst de inleiding, dan de spreekbeurten."""
    activiteit_soort = _tekst(activiteit.get("soort"))
    titel = _tekst(activiteit.findtext(_tag("titel")))
    onderwerp = _tekst(activiteit.findtext(_tag("onderwerp")))
    agendapunt_titel = titel or onderwerp
    agendapunt_onderwerp = onderwerp or titel
    parlisid = _tekst(activiteit.findtext(_tag("parlisid")))

    units: list[SpeechUnit] = []
    inleiding = _tekst_uit(activiteit.find(_tag("tekst")))
    if inleiding:
        units.append(
            SpeechUnit(
                soort="agendapunt_inleiding",
                tekst=inleiding,
                spreker_id=None,
                spreker_naam=None,
                spreker_fractie=None,
                spreker_functie=None,
                is_voorzitter=False,
                activiteit_soort=activiteit_soort,
                agendapunt_titel=agendapunt_titel,
                agendapunt_onderwerp=agendapunt_onderwerp,
                parlisid=parlisid,
                tijd_begin=_datumtijd(activiteit.findtext(_tag("aanvangstijd"))),
                tijd_eind=_datumtijd(activiteit.findtext(_tag("eindtijd"))),
            )
        )

    for deel in activiteit.iter(_tag("activiteitdeel")):
        unit = _unit_uit_deel(
            deel,
            activiteit_soort=activiteit_soort,
            agendapunt_titel=agendapunt_titel,
            agendapunt_onderwerp=agendapunt_onderwerp,
            parlisid=parlisid,
        )
        if unit is not None:
            units.append(unit)

    return units


def _unit_uit_deel(
    deel: ET.Element,
    *,
    activiteit_soort: str | None,
    agendapunt_titel: str | None,
    agendapunt_onderwerp: str | None,
    parlisid: str | None,
) -> SpeechUnit | None:
    """Bouw één unit uit een ``<activiteitdeel>``; ``None`` als er geen tekst is."""
    spreker = _lees_spreker(deel.find(_tag("spreker")))
    is_voorzitter = bool(spreker.functie and "voorzitter" in spreker.functie.lower())

    blokken: list[str] = []
    for woordvoerder in deel.iter(_tag("woordvoerder")):
        if _is_waar(woordvoerder.findtext(_tag("isvoorzitter"))):
            is_voorzitter = True
        blok = _tekst_uit(woordvoerder.find(_tag("tekst")))
        if blok:
            blokken.append(blok)

    for interrumpant in deel.iter(_tag("interrumpant")):
        regel = _interruptie_regel(interrumpant)
        if regel:
            blokken.append(regel)

    if not blokken:
        return None

    return SpeechUnit(
        soort="spreker",
        tekst="\n".join(blokken),
        spreker_id=spreker.id,
        spreker_naam=spreker.naam,
        spreker_fractie=spreker.fractie,
        spreker_functie=spreker.functie,
        is_voorzitter=is_voorzitter,
        activiteit_soort=activiteit_soort,
        agendapunt_titel=agendapunt_titel,
        agendapunt_onderwerp=agendapunt_onderwerp,
        parlisid=parlisid,
        tijd_begin=_datumtijd(deel.findtext(_tag("markeertijdbegin"))),
        tijd_eind=_datumtijd(deel.findtext(_tag("markeertijdeind"))),
    )


__all__ = ["NS", "ParsedVerslag", "SpeechUnit", "UnitSoort", "parse_verslag"]
