"""Pure helpers shared by the pg-hybrid retriever."""

from __future__ import annotations

import re

from wetvia.core import named_provision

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
    "rvotk": "Reglement van Orde Tweede Kamer",
    "bal": "Besluit activiteiten leefomgeving",
    "aow": "Algemene Ouderdomswet",
    "bkl": "Besluit kwaliteit leefomgeving",
}
_QUESTION_WORDS = """
    hoe wat wanneer waar welke waarom wie mag mogen moet moeten kan kunnen ik je mijn
    wij onze u graag uitleggen uitleg betekent houdt volgens staat over artikel art
    vertel geef maak mij kort deze dit dat voor van een in de het en is zijn er op bij
    geldt als wil dan of ook met onder aan hebben heb nog precies
    zegt staan gelden te om maken iemand hoeveel krijg tegen maximaal per ben hij
    wordt we ze dit graag meer kunnen nodig bijvoorbeeld
"""
_FILLER = frozenset(_QUESTION_WORDS.split())


def lexical_query(query: str) -> str:
    """Preserve explicit search syntax. Use focused Dutch terms for natural questions."""
    current = query.strip().split("\n")[-1]
    if named_provision(current) or re.search(r'"|(?:^|\s)-\w|\bOR\b', current):
        return current
    terms = re.findall(r"\d+(?:[.:]\d+)*[a-z]?\b|\w+", current.casefold())
    if not any(t[0].isdigit() for t in terms):
        focus = _procedural_terms(set(terms))
        if focus:
            return focus
    if not any(t in _FILLER or t in _ALIASES for t in terms):
        return current
    keywords = [_ALIASES.get(term, term) for term in terms if term not in _FILLER]
    if not keywords:
        return current
    return " ".join(dict.fromkeys(keywords))


def _procedural_terms(words: set[str]) -> str | None:
    """Map everyday wording to statutory vocabulary for the lexical channel only.

    Do not replace a more specific context such as a tax or migration procedure.
    The vector channel always receives the original question.
    """
    if words.intersection({"belasting", "asiel", "vreemdeling", "vreemdelingenwet", "strafrecht"}):
        return None
    if (
        "wie" in words
        and ("indienen" in words or "aanhangig" in words)
        and words.intersection(
            {
                "wetsvoorstel",
                "wetsvoorstellen",
                "initiatiefwetsvoorstel",
                "initiatiefwetsvoorstellen",
            }
        )
    ):
        return "initiatiefwetsvoorstel aanhangig OR Grondwet voorstellen wet ingediend"
    if words.intersection({"bezwaar", "bezwaarschrift", "beroep", "beroepschrift"}):
        if words.intersection({"lang", "tijd", "termijn", "weken", "dagen", "wanneer"}):
            return "termijn bezwaar beroepschrift Algemene wet bestuursrecht"
        if words.intersection({"inhoud", "staan", "bevatten", "gegevens", "eisen"}):
            return "bezwaar beroepschrift bevat Algemene wet bestuursrecht"
    if "omgevingsvergunning" in words and words.intersection(
        {"documenten", "bijlagen", "bescheiden", "stukken", "gegevens"}
    ):
        if words.intersection({"tekeningen", "bouwtekening", "tekening", "plattegrond"}):
            return "Omgevingsregeling bouwactiviteit tekening"
        return "Omgevingsregeling omgevingsvergunning aanvraag algemene aanvraagvereisten"
    if "proeftijd" in words and words.intersection({"contract", "arbeidscontract", "baan"}):
        return "proeftijd arbeidsovereenkomst"
    if "opzegtermijn" in words:
        if words.intersection({"huurder", "verhuurder", "huur", "huurwoning"}):
            return "huur opzegging termijn huurder"
        if words.intersection({"werkgever", "werknemer", "arbeidsovereenkomst"}):
            return "werknemer opzegging werkgever termijn"
    return None


# Additional search terms, never assertions or legal conclusions. Keep the
# original exact query separate, including quotes, negation and identifiers.
_RELATED = {
    "aanvraag": "aanvrager beschikking",
    "diefstal": "wegnemen",
    "straf": "gestraft",
    "documenten": "bescheiden",
    "bijlagen": "bescheiden",
    "omgevingsvergunning": "omgevingsregeling aanvraag",
    "vergunningvrij": "verbod vergunning",
    "initiatiefwetsvoorstel": "initiatiefnemer aanhangig",
    "wetsvoorstel": "voorstel wet",
    "bezwaar": "bezwaarschrift",
    "beroep": "beroepschrift",
    "ontslag": "opzegging arbeidsovereenkomst",
    "arbeidscontract": "arbeidsovereenkomst",
    "huurwoning": "woonruimte",
    "vakantiedagen": "vakantie",
    "trouwen": "huwelijk",
    "erft": "erfgenamen",
    "autorijden": "bestuurder voertuig",
    "bier": "alcoholhoudende drank",
    "verjaart": "verjaring",
}


def related_terms(query: str) -> list[str]:
    """Bounded lexical backoff. Never relax operators, numbers or article lookups."""
    if re.search(r'"|(?:^|\s)-\w|\bOR\b|\d', query):
        return []
    words = [w for w in re.findall(r"\w+", query.casefold()) if len(w) >= 4 and w not in _FILLER]
    if not words or len(words) > 12:
        return []
    extra = [word for w in words for word in _RELATED.get(w, "").split()]
    if len(words) == 1 and not extra:
        return []
    return list(dict.fromkeys([*words, *extra]))[:16]
