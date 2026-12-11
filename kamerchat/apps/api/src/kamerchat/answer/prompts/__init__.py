"""Promptteksten van de answer-pipeline.

De tekst staat als ``.md`` naast deze module en wordt met
:mod:`importlib.resources` geladen, niet met een relatief pad: dan werkt het ook
als het pakket uit een wheel of zip komt.
"""

from __future__ import annotations

from functools import cache
from importlib import resources

_BRONBESTAND = "answer_nl.md"


@cache
def laad_systeemprompt() -> str:
    """Lees de Nederlandse systeemprompt (eenmalig, daarna uit de cache)."""
    return resources.files(__name__).joinpath(_BRONBESTAND).read_text(encoding="utf-8")


__all__ = ["laad_systeemprompt"]
