"""Tekstnormalisatie die SQL niet kan: lowercase, zonder diakritische tekens.

``unaccent()`` is STABLE en mag daarom niet in een generated column. Daarom
berekenen we zoeknamen in Python en schrijven we ze als kolom weg.
"""

from __future__ import annotations

import re
import unicodedata

_WITRUIMTE = re.compile(r"\s+")
_NIET_WOORD = re.compile(r"[^\w\s-]", re.UNICODE)


def strip_diakritiek(tekst: str) -> str:
    """Verwijder combining marks na NFKD-decompositie."""
    ontleed = unicodedata.normalize("NFKD", tekst)
    return "".join(teken for teken in ontleed if not unicodedata.combining(teken))


def normaliseer_witruimte(tekst: str) -> str:
    """Collapse alle witruimte, verwijder nbsp en soft hyphens."""
    schoon = (
        tekst.replace("\u00a0", " ")
        .replace("\u00ad", "")
        .replace("\ufeff", "")
        .replace("\u200b", "")
    )
    return _WITRUIMTE.sub(" ", schoon).strip()


def normaliseer_zoek(tekst: str) -> str:
    """Naam of fractie zoals we hem in ``spreker_zoek`` en ``zoeknaam`` zetten."""
    return _NIET_WOORD.sub(" ", strip_diakritiek(tekst).lower()).strip()


__all__ = ["normaliseer_witruimte", "normaliseer_zoek", "strip_diakritiek"]
