"""Pure helpers shared by the pg-hybrid retriever."""

from __future__ import annotations

import re

QUERY_INSTRUCTION = "Zoek de wettelijke bepalingen die relevant zijn voor de vraag."
ARTICLE_REFERENCE_PATTERN = re.compile(r"\b\d+[.:]\d+[a-z]?\b", re.IGNORECASE)


def extract_article_references(query: str) -> tuple[str, ...]:
    """Extract complete article numbers without matching numeric substrings."""
    return tuple(
        dict.fromkeys(match.group(0).lower() for match in ARTICLE_REFERENCE_PATTERN.finditer(query))
    )


# websearch_to_tsquery ANDs every remaining term. A previous question or
# conversational filler can otherwise eliminate the entire lexical channel.
_ALIASES = {
    "awb": "Algemene wet bestuursrecht",
    "woo": "Wet open overheid",
    "bbl": "Besluit bouwwerken leefomgeving",
    "bkl": "Besluit kwaliteit leefomgeving",
}
_QUESTION_WORDS = """
    hoe wat wanneer waar welke waarom wie mag mogen moet moeten kan kunnen ik je mijn
    wij onze u graag uitleggen uitleg betekent houdt volgens staat over artikel art
    vertel geef maak mij kort deze dit dat voor van een in de het en is zijn er op bij
    geldt als wil dan of ook met onder aan hebben heb nog precies
"""
_FILLER = frozenset(_QUESTION_WORDS.split())


def lexical_query(query: str) -> str:
    """Preserve explicit search syntax. Use focused Dutch terms for natural questions."""
    current = query.strip().split("\n")[-1]
    if re.search(r'"|(?:^|\s)-\w|\bOR\b', current):
        return current
    terms = re.findall(r"\d+(?:[.:]\d+)*[a-z]?\b|\w+", current.casefold())
    if not any(t in _FILLER or t in _ALIASES for t in terms):
        return current
    keywords = [_ALIASES.get(term, term) for term in terms if term not in _FILLER]
    if not keywords:
        return current
    return " ".join(dict.fromkeys(keywords))
