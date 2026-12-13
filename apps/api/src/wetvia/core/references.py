"""Shared Dutch provision notation. Resolve an explicit citation, never a topic guess."""

import re
from dataclasses import dataclass

# BWB identifiers checked against the public SRU titles, 2026-12-13.
_BOOKS = {
    "1": "BWBR0002656",
    "2": "BWBR0003045",
    "3": "BWBR0005291",
    "4": "BWBR0002761",
    "5": "BWBR0005288",
    "6": "BWBR0005289",
    "7": "BWBR0005290",
    "7a": "BWBR0006000",
    "8": "BWBR0005034",
    "10": "BWBR0030068",
}
_LAWS = {
    "BWBR0001840": ("grondwet", "gw"),
    "BWBR0005537": ("algemene wet bestuursrecht", "awb"),
    "BWBR0044975": (
        "reglement van orde van de tweede kamer",
        "reglement van orde tweede kamer",
        "rvotk",
    ),
    "BWBR0005730": ("aanwijzingen voor de regelgeving",),
    "BWBR0004627": ("kieswet",),
    "BWBR0002367": ("wet op de raad van state",),
    "BWBR0004287": ("bekendmakingswet",),
    "BWBR0045754": ("wet open overheid", "woo"),
    "BWBR0037885": ("omgevingswet",),
    "BWBR0045528": ("omgevingsregeling",),
    "BWBR0041278": ("omgevingsbesluit",),
    "BWBR0041297": ("besluit bouwwerken leefomgeving", "bbl"),
    "BWBR0041313": ("besluit kwaliteit leefomgeving", "bkl"),
    "BWBR0041330": ("besluit activiteiten leefomgeving", "bal"),
    "BWBR0005416": ("gemeentewet",),
    "BWBR0005645": ("provinciewet",),
    "BWBR0005108": ("waterschapswet",),
    "BWBR0002221": ("algemene ouderdomswet", "aow"),
    "BWBR0001854": ("wetboek van strafrecht", "sr"),
    "BWBR0001903": ("wetboek van strafvordering", "sv"),
    "BWBR0001827": ("wetboek van burgerlijke rechtsvordering", "rv"),
    "BWBR0006622": ("wegenverkeerswet 1994", "wegenverkeerswet", "wvw 1994", "wvw"),
    "BWBR0004825": ("reglement verkeersregels en verkeerstekens 1990", "rvv 1990"),
    "BWBR0005181": ("woningwet",),
    "BWBR0037521": ("erfgoedwet",),
    "BWBR0002458": ("alcoholwet",),
    "BWBR0015703": ("participatiewet",),
    "BWBR0018450": ("zorgverzekeringswet", "zvw"),
    "BWBR0035362": ("wet maatschappelijke ondersteuning 2015", "wmo 2015"),
    "BWBR0034925": ("jeugdwet",),
    "BWBR0007671": ("arbeidstijdenwet",),
    "BWBR0002747": ("wet op de ondernemingsraden", "wor"),
}
_NAMES = {word: key for key, words in _LAWS.items() for word in words}
_LAW = re.compile(
    r"\b(?:bwbr[0-9]{7}|"
    + "|".join(re.escape(n) for n in sorted(_NAMES, key=len, reverse=True))
    + r")\b"
)
_NR = r"[0-9]+(?:[.:][0-9]+)*[a-z]{0,3}(?![\w])(?![.:][0-9])"
_ART = re.compile(rf"\b(?:artikel|art\.?)\s+({_NR})")
_BW = re.compile(r"\b(?:bw|burgerlijk wetboek)\b")
_BOOK = re.compile(r"\bboek\s+(7a|10|[1-8])\b")
_BW_SHORT = re.compile(r"\b(7a|10|[1-8]):([0-9]+[a-z]{0,3})\b(?![.:]\d)")
_LETTER = re.compile(r"\b(?:artikel|art\.?)\s+([a-z]{1,2})\s+([0-9]+[a-z]?)\b")
_NUMBER_LIST = re.compile(r"\d[a-z]?\s*(?:en|of|tot en met|t/m|,|-)\s*\d")


@dataclass(frozen=True)
class Provision:
    bwb_id: str
    artikel: str


def provision_aliases() -> dict[str, str]:
    """Separate copy for the exact-reference resolver in the laptop client."""
    return dict(_NAMES) | {"boek " + book: bwb for book, bwb in _BOOKS.items()}


def provision_label(bwb_id: str, article: str) -> str:
    """Render a canonical BW book:article citation for the source identifier."""
    for book, identifier in _BOOKS.items():
        if identifier == bwb_id:
            return f"{book}:{article}"
    return article


def named_provision(query: str) -> Provision | None:
    """Resolve one unambiguous law and provision in the current turn only.

    Comparisons, lists, search operators and dates are not interpreted as
    individual provision requests. An absent law or article stays unresolved.
    """
    line = query.strip().split("\n")[-1]
    if re.search(r'"|(?:^|\s)-\w|\bOR\b', line):
        return None
    text = " ".join(line.casefold().split())
    if _NUMBER_LIST.search(text) or "artikelen " in text:
        return None
    keys = {_NAMES.get(m[0], m[0].upper()) for m in _LAW.finditer(text)}
    articles = set(_ART.findall(text))
    if len(articles) > 1 or len(keys) > 1:
        return None
    if _BW.search(text):
        short = set(_BW_SHORT.findall(text))
        books = set(_BOOK.findall(text))
        if len(books) > 1 or len(short) > 1:
            return None
        if short:
            book, number = next(iter(short))
            if (books and book not in books) or (articles and f"{book}:{number}" not in articles):
                return None
        elif books and articles:
            book, number = next(iter(books)), next(iter(articles))
        else:
            return None
        if keys and _BOOKS[book] not in keys:
            return None
        return Provision(_BOOKS[book], number)
    if not keys:
        return None
    key = next(iter(keys))
    if key == "BWBR0005730":
        labels = set(re.findall(r"\baanwijzing\s+(\d+\.\d+[a-z]?)\b", text))
        if len(labels) == 1 and not articles:
            return Provision(key, "Aanwijzing " + next(iter(labels)))
    if key == "BWBR0004627":
        prefix = set(_LETTER.findall(text))
        if len(prefix) == 1 and not articles:
            part, number = next(iter(prefix))
            return Provision(key, f"{part.capitalize()} {number}")
    if not articles:
        # Without 'artikel', require an adjacent regulation name and a
        # multi-part number to avoid treating an ordinary count as a citation.
        for law in _LAW.finditer(text):
            before = re.search(r"\b([0-9]+[.:][0-9]+[a-z]?)\s+$", text[: law.start()])
            after = re.match(r"\s+([0-9]+[.:][0-9]+[a-z]?)\b", text[law.end() :])
            for match in (before, after):
                if match:
                    articles.add(match[1])
    if len(articles) != 1:
        return None
    label = next(iter(articles))
    if key == "BWBR0005537":
        label = label.replace(".", ":")
    return Provision(key, label)
