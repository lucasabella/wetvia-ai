"""Citatieverificatie: een citaat bestaat alleen als het letterlijk in de bron staat.

Deze module staat in de laag *onder* ``kamerchat.answer`` en mag daar dus niet van
importeren. Daarom zijn :func:`verifieer_citaten` en
:func:`verwijder_punten_zonder_bron` generiek over wat ze krijgen: elke klasse met
de juiste attributen voldoet. De concreet gebruikte modellen
(:class:`kamerchat.answer.schema.Citation` en
:class:`kamerchat.answer.schema.AnswerPoint`) leveren daardoor gewoon hun eigen
type terug, zonder dat hier bekend is dat ze bestaan.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Collection, Mapping, Sequence
from typing import Any, Protocol, Self
from uuid import UUID

from kamerchat.retrieval.ports import SourceChunk

#: Een quote moet minstens dit aantal woorden hebben om controleerbaar te zijn.
MIN_WOORDEN_QUOTE = 3

# Aanhalingstekens en koppeltekens zeggen niets over de inhoud van een citaat:
# het model schrijft vaak rechte quotes waar de bron typografische heeft (en
# andersom), en "kabinet-Rutte" tegenover "kabinet Rutte" is hetzelfde citaat.
# Als escapes, zodat niemand (of een editor) ze per ongeluk "corrigeert":
# rechte en typografische quotes, guillemets, prime/double-prime, en de
# koppeltekens U+002D en U+2010 … U+2015 plus het minteken U+2212.
_SCHUINE_QUOTES = "\"'`\u00b4\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f\u2032\u2033"
_GUILLEMETS = "\u00ab\u00bb\u2039\u203a"
_KOPPELTEKENS = "-\u2010\u2011\u2012\u2013\u2014\u2015\u2212"
_SCHEIDINGSTEKENS = frozenset(_SCHUINE_QUOTES + _GUILLEMETS + _KOPPELTEKENS)


class CiteerbaarCitaat(Protocol):
    """Wat de verifier van één citaat nodig heeft."""

    @property
    def bron_id(self) -> UUID:
        """De chunk waar het citaat uit komt."""

        ...

    @property
    def quote(self) -> str:
        """De letterlijke passage."""

        ...


class HerbouwbaarPunt(Protocol):
    """Wat de verifier van één punt nodig heeft: leesbaar én opnieuw te bouwen."""

    @property
    def tekst(self) -> str:
        """De bewering."""

        ...

    @property
    def bron_ids(self) -> list[UUID]:
        """De bronnen waar de bewering op rust."""

        ...

    def model_copy(self, *, update: Mapping[str, Any] | None = None, deep: bool = False) -> Self:
        """Kopieer het punt met aangepaste velden (pydantic-contract)."""

        ...


def normalizeer(tekst: str) -> str:
    """Normaliseer tekst voor een letterlijke substring-controle.

    Lowercase, diakritische tekens weg, aanhalingstekens en koppeltekens naar een
    spatie en alle witruimte teruggebracht tot één spatie. De *inhoud* blijft
    ongewijzigd: er wordt niet gestemd, niet gesynonymiseerd en niets geschrapt.
    """
    zonder_vorm = unicodedata.normalize("NFKD", tekst)
    zonder_accenten = "".join(teken for teken in zonder_vorm if not unicodedata.combining(teken))
    omgezet = "".join(
        " " if teken in _SCHEIDINGSTEKENS else teken for teken in zonder_accenten.lower()
    )
    return " ".join(omgezet.split())


def quote_staat_in_bron(quote: str, bron_tekst: str) -> bool:
    """Staat ``quote`` letterlijk in ``bron_tekst``, na normalisatie van beide?

    Een quote van minder dan :data:`MIN_WOORDEN_QUOTE` woorden is niet te
    controleren en telt daarom als onwaar.
    """
    genormaliseerde_quote = normalizeer(quote)
    if len(genormaliseerde_quote.split()) < MIN_WOORDEN_QUOTE:
        return False
    return genormaliseerde_quote in normalizeer(bron_tekst)


def verifieer_citaten[CitaatT: CiteerbaarCitaat](
    citaten: Sequence[CitaatT], bronnen: Mapping[UUID, SourceChunk]
) -> tuple[list[CitaatT], list[str]]:
    """Houd alleen citaten over die letterlijk in een meegestuurde bron staan.

    Retourneert de overgebleven citaten plus één Nederlandse notitie per
    verwijdering, zodat de UI eerlijk kan vertellen wat er is weggehaald.
    """
    gecontroleerd: list[CitaatT] = []
    notes: list[str] = []
    for citaat in citaten:
        bron = bronnen.get(citaat.bron_id)
        if bron is None:
            notes.append(
                f"Citaat verworpen: bron {citaat.bron_id} hoort niet bij de meegestuurde bronnen."
            )
            continue
        if len(normalizeer(citaat.quote).split()) < MIN_WOORDEN_QUOTE:
            notes.append(
                f"Citaat verworpen: de passage uit {_bron_kenmerk(bron)} is korter dan "
                f"{MIN_WOORDEN_QUOTE} woorden en daarmee niet controleerbaar."
            )
            continue
        if not quote_staat_in_bron(citaat.quote, bron.tekst):
            notes.append(
                f"Citaat verworpen: de passage staat niet letterlijk in de bron van "
                f"{_bron_kenmerk(bron)}."
            )
            continue
        gecontroleerd.append(citaat)
    return gecontroleerd, notes


def verwijder_punten_zonder_bron[PuntT: HerbouwbaarPunt](
    punten: Sequence[PuntT], geldige_ids: Collection[UUID]
) -> tuple[list[PuntT], list[str]]:
    """Haal punten weg die op geen enkele geldige bron rusten.

    Een punt dat verwijst naar een mix van geldige en ongeldige id's blijft
    staan; de ongeldige id's worden uit ``bron_ids`` gefilterd. Alleen een punt
    zonder enige geldige verwijzing verdwijnt.
    """
    behouden: list[PuntT] = []
    notes: list[str] = []
    for nummer, punt in enumerate(punten, start=1):
        geldig = [bron_id for bron_id in punt.bron_ids if bron_id in geldige_ids]
        if not geldig:
            notes.append(
                f"Punt {nummer} verwijderd: geen van de bronverwijzingen hoort bij de "
                "gebruikte bronnen."
            )
            continue
        if len(geldig) != len(punt.bron_ids):
            aantal = len(punt.bron_ids) - len(geldig)
            notes.append(
                f"Punt {nummer} ingekort: {aantal} onbekende bronverwijzing(en) geschrapt."
            )
            behouden.append(punt.model_copy(update={"bron_ids": geldig}))
            continue
        behouden.append(punt)
    return behouden, notes


def _bron_kenmerk(bron: SourceChunk) -> str:
    """Korte, menselijke aanduiding van een bron voor in een notitie."""
    meta = bron.metadata
    spreker = meta.spreker_naam or "onbekende spreker"
    fractie = f" ({meta.spreker_fractie})" if meta.spreker_fractie else ""
    return f"{spreker}{fractie}, {meta.datum.isoformat()}"


__all__ = [
    "MIN_WOORDEN_QUOTE",
    "CiteerbaarCitaat",
    "HerbouwbaarPunt",
    "normalizeer",
    "quote_staat_in_bron",
    "verifieer_citaten",
    "verwijder_punten_zonder_bron",
]
