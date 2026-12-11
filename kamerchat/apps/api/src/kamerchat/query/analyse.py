"""Zet een vraag om in een zoekplan: zoektekst plus harde filters.

Deterministisch waar het kan (jaartallen, fractieafkortingen), met een optionele
LLM-stap voor persoonsnamen. Faalt de LLM, dan blijft het deterministische deel
staan: query-analyse mag een vraag nooit blokkeren.
"""

from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date

from kamerchat.llm.ports import ChatMessage, LlmProvider
from kamerchat.retrieval.ports import Filters

# Fractieafkortingen zoals ze in de verslagen voorkomen. Uitgebreid met namen die
# in de praktijk als synoniem worden gebruikt.
FRACTIES: dict[str, str] = {
    "vvd": "VVD",
    "d66": "D66",
    "cda": "CDA",
    "sp": "SP",
    "pvda": "PvdA",
    "pvda-groenlinks": "GroenLinks-PvdA",
    "groenlinks": "GroenLinks",
    "pvvd": "PvdD",
    "pvdd": "PvdD",
    "partij voor de dieren": "PvdD",
    "pvv": "PVV",
    "partij voor de vrijheid": "PVV",
    "sgp": "SGP",
    "christenunie": "ChristenUnie",
    "cu": "ChristenUnie",
    "denk": "DENK",
    "fvd": "FvD",
    "forum voor democratie": "FvD",
    "50plus": "50PLUS",
    "50 plus": "50PLUS",
    "bbb": "BBB",
    "boerburgerbeweging": "BBB",
    "volt": "Volt",
    "ja21": "JA21",
    "nsc": "NSC",
    "nieuw sociaal contract": "NSC",
    "bij1": "BIJ1",
}

_JAAR = re.compile(r"\b(20\d{2})\b")
_JAARREEKS = re.compile(r"\b(20\d{2})\s*[-/\u2013]\s*(20\d{2})\b")
_WOORD = re.compile(r"[\w-]+", re.UNICODE)

_SPREKER_PROMPT = (
    "Je krijgt een vraag over de Nederlandse Tweede Kamer. Haal er alleen de "
    "zoekparameters uit die er expliciet in staan. Verzin niets.\n"
    'Antwoord met JSON: {"spreker": string|null, "fractie": string|null, '
    '"van": "YYYY-MM-DD"|null, "tot": "YYYY-MM-DD"|null, "zoektekst": string}\n'
    "zoektekst is de vraag zonder namen, fracties en datums.\n"
    "Vandaag is VANDAAG."
)


@dataclass(frozen=True, slots=True)
class Zoekplan:
    """Wat de retriever en de pipeline nodig hebben."""

    zoektekst: str
    filters: Filters = field(default_factory=Filters)
    uitleg: str = ""


def _vind_fractie(vraag: str) -> str | None:
    laag = vraag.lower()
    for sleutel in sorted(FRACTIES, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(sleutel)}(?!\w)", laag):
            return FRACTIES[sleutel]
    return None


def _vind_periode(vraag: str) -> tuple[date | None, date | None]:
    """Periode met een inclusieve ``tot``, gelijk aan het retriever-filter."""
    reeks = _JAARREEKS.search(vraag)
    if reeks:
        van, tot = int(reeks.group(1)), int(reeks.group(2))
        if van > tot:
            van, tot = tot, van
        return date(van, 1, 1), date(tot, 12, 31)
    jaren = sorted({int(jaar) for jaar in _JAAR.findall(vraag)})
    if not jaren:
        return None, None
    if len(jaren) == 1:
        return date(jaren[0], 1, 1), date(jaren[0], 12, 31)
    return date(jaren[0], 1, 1), date(jaren[-1], 12, 31)


def _zoektekst(vraag: str, fractie: str | None, spreker: str | None) -> str:
    tekst = _JAARREEKS.sub(" ", vraag)
    tekst = _JAAR.sub(" ", tekst)
    for term in filter(None, (fractie, spreker)):
        tekst = re.sub(rf"(?<!\w){re.escape(term)}(?!\w)", " ", tekst, flags=re.IGNORECASE)
    schoon = " ".join(_WOORD.findall(tekst))
    return schoon or vraag


def _datum(waarde: object) -> date | None:
    if not isinstance(waarde, str) or len(waarde) < 10:
        return None
    try:
        return date.fromisoformat(waarde[:10])
    except ValueError:
        return None


async def _vraag_llm(llm: LlmProvider, vraag: str, vandaag: date) -> dict[str, object] | None:
    try:
        ruw = await llm.generate_json(
            [
                ChatMessage(
                    role="system",
                    content=_SPREKER_PROMPT.replace("VANDAAG", vandaag.isoformat()),
                ),
                ChatMessage(role="user", content=vraag),
            ],
            schema={
                "type": "object",
                "properties": {
                    "spreker": {"type": ["string", "null"]},
                    "fractie": {"type": ["string", "null"]},
                    "van": {"type": ["string", "null"]},
                    "tot": {"type": ["string", "null"]},
                    "zoektekst": {"type": "string"},
                },
                "required": ["spreker", "fractie", "van", "tot", "zoektekst"],
                "additionalProperties": False,
            },
            temperature=0.0,
            max_tokens=300,
        )
        parsed = json.loads(ruw)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


async def analyseer(
    vraag: str,
    *,
    llm: LlmProvider | None = None,
    resolve_spreker: Callable[[str], Awaitable[str | None]] | None = None,
    vandaag: date | None = None,
) -> Zoekplan:
    """Bouw een zoekplan. Zonder LLM blijft alleen het deterministische deel over."""
    vandaag = vandaag or date.today()
    fractie = _vind_fractie(vraag)
    van, tot = _vind_periode(vraag)
    spreker: str | None = None
    uitleg: list[str] = []

    if llm is not None:
        llm_plan = await _vraag_llm(llm, vraag, vandaag)
        if llm_plan is not None:
            kandidaat = llm_plan.get("spreker")
            if isinstance(kandidaat, str) and kandidaat.strip() and resolve_spreker is not None:
                spreker = await resolve_spreker(kandidaat.strip())
                if spreker:
                    uitleg.append(f"spreker={spreker}")
            if fractie is None and isinstance(llm_plan.get("fractie"), str):
                waarde = str(llm_plan["fractie"]).strip()
                fractie = FRACTIES.get(waarde.lower(), waarde or None)
            if van is None:
                van = _datum(llm_plan.get("van"))
            if tot is None:
                tot = _datum(llm_plan.get("tot"))

    if fractie:
        uitleg.append(f"fractie={fractie}")
    if van or tot:
        uitleg.append(f"periode={van or '...'}..{tot or '...'}")

    return Zoekplan(
        zoektekst=_zoektekst(vraag, fractie, spreker),
        filters=Filters(van=van, tot=tot, fractie=fractie, spreker=spreker),
        uitleg=", ".join(uitleg),
    )


__all__ = ["FRACTIES", "Zoekplan", "analyseer"]
