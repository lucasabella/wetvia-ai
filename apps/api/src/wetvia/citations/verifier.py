"""Pure citation, validity-date, and measurement-pair checks."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import UUID

_MEASUREMENT_UNITS = (
    "millimeters?",
    "centimeters?",
    "kilometers?",
    "meters?",
    "millimeter",
    "centimeter",
    "kilometer",
    "kilogram(?:men)?",
    "gram(?:men)?",
    "milliliter",
    "millilitre",
    "liter",
    "litre",
    "uur|uren",
    "minuut|minuten",
    "seconde|seconden",
    "graad|graden",
    "m[²2]",
    "cm[²2]",
    "m[³3]",
    "cm[³3]",
    "mm",
    "cm",
    "km",
    "kg",
    "ml",
    "cl",
    "dl",
    "l",
    "g",
    "m",
    "%",
    "°c",
)
_BARE_QUANTITIES = (
    "jaar",
    "jaren",
    "maand",
    "maanden",
    "week",
    "weken",
    "dag",
    "dagen",
    "woning",
    "woningen",
    "gebouw",
    "gebouwen",
    "bijgebouw",
    "bijgebouwen",
    "persoon",
    "personen",
    "mens",
    "mensen",
    "bouwlaag",
    "bouwlagen",
    "woonlaag",
    "woonlagen",
    "verdieping",
    "verdiepingen",
    "etage",
    "etages",
    "vergunning",
    "vergunningen",
)
_UNIT_PATTERN = "|".join(sorted(_MEASUREMENT_UNITS, key=len, reverse=True))
_BARE_QUANTITY_PATTERN = "|".join(sorted(_BARE_QUANTITIES, key=len, reverse=True))
_NUMBER_PATTERN = r"[+-]?\d+(?:[.,]\d+)?"
_MEASUREMENT_PATTERN = re.compile(
    rf"(?<![\w.-])(?P<number>{_NUMBER_PATTERN})\s*"
    rf"(?P<unit>{_UNIT_PATTERN})(?!\w)",
    re.IGNORECASE,
)
_BARE_QUANTITY_RE = re.compile(
    rf"(?<![\w.-])(?P<number>{_NUMBER_PATTERN})\s+"
    rf"(?P<unit>{_BARE_QUANTITY_PATTERN})(?!\w)",
    re.IGNORECASE,
)
_CARDINAL_WORDS = {
    "één": 1,
    "eén": 1,
    "twee": 2,
    "drie": 3,
    "vier": 4,
    "vijf": 5,
    "zes": 6,
    "zeven": 7,
    "acht": 8,
    "negen": 9,
    "tien": 10,
    "elf": 11,
    "twaalf": 12,
    "dertien": 13,
    "veertien": 14,
    "vijftien": 15,
    "zestien": 16,
    "zeventien": 17,
    "achttien": 18,
    "negentien": 19,
    "twintig": 20,
    "dertig": 30,
    "veertig": 40,
    "vijftig": 50,
    "zestig": 60,
    "zeventig": 70,
    "tachtig": 80,
    "negentig": 90,
    "honderd": 100,
}
_CARDINAL_COMPOUND_RE = re.compile(
    r"(?P<ones>een|twee|drie|vier|vijf|zes|zeven|acht|negen)(?:en|ën)"
    r"(?P<tens>twintig|dertig|veertig|vijftig|zestig|zeventig|tachtig|negentig)",
    re.IGNORECASE,
)
# Plain "een" is left out: in "een maand" it is usually the article, not a count.
_CARDINAL_PATTERN = "|".join(
    [_CARDINAL_COMPOUND_RE.pattern, *sorted(_CARDINAL_WORDS, key=len, reverse=True)]
)
_CARDINAL_QUANTITY_RE = re.compile(
    rf"(?<![\w.-])(?P<number>{_CARDINAL_PATTERN})\s+"
    rf"(?P<unit>{_UNIT_PATTERN}|{_BARE_QUANTITY_PATTERN})(?!\w)",
    re.IGNORECASE,
)
# Legal deadlines are often ordinal: "niet later dan de vijfde dag" is a 5-day term.
_ORDINAL_NUMBERS = {
    "eerste": 1,
    "tweede": 2,
    "derde": 3,
    "vierde": 4,
    "vijfde": 5,
    "zesde": 6,
    "zevende": 7,
    "achtste": 8,
    "negende": 9,
    "tiende": 10,
    "elfde": 11,
    "twaalfde": 12,
    "dertiende": 13,
    "veertiende": 14,
    "vijftiende": 15,
    "zestiende": 16,
    "zeventiende": 17,
    "achttiende": 18,
    "negentiende": 19,
    "twintigste": 20,
    "dertigste": 30,
}
_ORDINAL_QUANTITY_RE = re.compile(
    rf"(?<![\w.-])(?P<number>{'|'.join(sorted(_ORDINAL_NUMBERS, key=len, reverse=True))})\s+"
    r"(?P<unit>jaar|maand|week|dag|uur)(?!\w)",
    re.IGNORECASE,
)
_EURO_NUMBER = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
_EURO_RE = re.compile(
    rf"€\s*(?P<before>{_EURO_NUMBER})"
    rf"|(?<![\w.,])(?P<after>{_EURO_NUMBER})\s*(?:euro|eur)(?!\w)",
    re.IGNORECASE,
)
_THOUSANDS_ONLY = re.compile(r"\d{1,3}(?:\.\d{3})+")
_IDENTIFIER_PREFIX = re.compile(
    r"(?:artikel(?:nummer)?|art\.?|hoofdstuk|paragraaf|lid|onderdeel|bijlage|"
    r"ecli|bwb(?:[- ]?id)?|id|nr\.?|nummer)\s*(?:[:#]\s*)?\Z",
    re.IGNORECASE,
)
_ISO_DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
_ARTICLE_REFERENCE_RE = re.compile(
    r"\bartikel\s+(?P<artikel>\d+(?:[.:]\d+)*[a-z]?)(?![a-z0-9])(?![.,]\d)"
    r"(?:\s*,?\s*(?:lid\s+(?P<lid_direct>\d+)\b"
    r"|(?P<lid_number>\d+)(?:e|de|ste)?\s+lid\b"
    r"|(?:het\s+)?(?P<lid_word>[a-z]+)\s+lid\b))?",
    re.IGNORECASE,
)
_ORDINAL_WORDS = {
    "eerste": "1",
    "tweede": "2",
    "derde": "3",
    "vierde": "4",
    "vijfde": "5",
    "zesde": "6",
    "zevende": "7",
    "achtste": "8",
    "negende": "9",
    "tiende": "10",
    "elfde": "11",
    "twaalfde": "12",
    "dertiende": "13",
    "veertiende": "14",
    "vijftiende": "15",
    "zestiende": "16",
    "zeventiende": "17",
    "achttiende": "18",
    "negentiende": "19",
    "twintigste": "20",
}
_UNIT_ALIASES = {
    "millimeter": "mm",
    "millimeters": "mm",
    "centimeter": "cm",
    "centimeters": "cm",
    "kilometer": "km",
    "kilometers": "km",
    "meter": "m",
    "meters": "m",
    "kilogram": "kg",
    "kilogrammen": "kg",
    "gram": "g",
    "grammen": "g",
    "milliliter": "ml",
    "millilitre": "ml",
    "liter": "l",
    "litre": "l",
    "uur": "uur",
    "uren": "uur",
    "minuut": "minuut",
    "minuten": "minuut",
    "seconde": "seconde",
    "seconden": "seconde",
    "graad": "graad",
    "graden": "graad",
    "jaar": "jaar",
    "jaren": "jaar",
    "maand": "maand",
    "maanden": "maand",
    "week": "week",
    "weken": "week",
    "dag": "dag",
    "dagen": "dag",
    "woning": "woning",
    "woningen": "woning",
    "gebouw": "gebouw",
    "gebouwen": "gebouw",
    "bijgebouw": "bijgebouw",
    "bijgebouwen": "bijgebouw",
    "persoon": "persoon",
    "personen": "persoon",
    "mens": "mens",
    "mensen": "mens",
    "bouwlaag": "bouwlaag",
    "bouwlagen": "bouwlaag",
    "woonlaag": "woonlaag",
    "woonlagen": "woonlaag",
    "verdieping": "verdieping",
    "verdiepingen": "verdieping",
    "etage": "etage",
    "etages": "etage",
    "vergunning": "vergunning",
    "vergunningen": "vergunning",
    "m2": "m²",
    "cm2": "cm²",
    "m3": "m³",
    "cm3": "cm³",
    "°c": "°c",
}


@dataclass(frozen=True, slots=True)
class CitationSource:
    """Only the source facts needed by verification; no retrieval dependency."""

    chunk_id: UUID
    text: str
    geldig_vanaf: date | str
    geldig_tot: date | str | None
    status: str
    artikel_status: str
    artikel: str = ""
    lid: str | None = None


@dataclass(frozen=True, slots=True)
class CitationClaim:
    """One generated claim and its asserted chunk IDs."""

    text: str
    source_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class VerifiedClaim:
    """Claim index and the valid source IDs retained for that claim."""

    point_index: int
    source_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Pure verifier result; notes are for diagnostics, not model input."""

    verified_claims: tuple[VerifiedClaim, ...]
    removed_count: int
    notes: tuple[str, ...]

    @property
    def strict_majority_removed(self) -> bool:
        total = len(self.verified_claims) + self.removed_count
        return total > 0 and self.removed_count * 2 > total


def parse_iso_date(value: date | str) -> date | None:
    """Parse a date without accepting datetimes, loose ISO forms, or invalid days."""
    if isinstance(value, datetime):
        return None
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or _ISO_DATE_PATTERN.fullmatch(value) is None:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def extract_quantities(text: str) -> frozenset[tuple[Decimal, str]]:
    """Return normalized numeric measurements, counts, and time quantities.

    Bare quantities use a short legal-domain noun allowlist; arbitrary number/noun
    pairs are excluded so article references and identifiers do not become claims.
    """
    quantities: set[tuple[Decimal, str]] = set()
    for pattern in (
        _MEASUREMENT_PATTERN,
        _BARE_QUANTITY_RE,
        _CARDINAL_QUANTITY_RE,
        _ORDINAL_QUANTITY_RE,
    ):
        for match in pattern.finditer(text):
            if _identifier_precedes(text, match.start()):
                continue
            quantity = _normalized_quantity(match.group("number"), match.group("unit"))
            if quantity is not None:
                quantities.add(quantity)
    for match in _EURO_RE.finditer(text):
        amount = _euro_amount(match.group("before") or match.group("after"))
        if amount is not None:
            quantities.add((amount, "€"))
    return frozenset(quantities)


def _euro_amount(number_text: str) -> Decimal | None:
    """Read Dutch money notation: ``2.337,00`` and ``2.337`` are 2337, ``14,99`` is 14.99."""
    if "," in number_text or _THOUSANDS_ONLY.fullmatch(number_text):
        number_text = number_text.replace(".", "").replace(",", ".")
    try:
        amount = Decimal(number_text)
    except InvalidOperation:
        return None
    return amount.normalize() if amount.is_finite() else None


def extract_measurements(text: str) -> frozenset[tuple[Decimal, str]]:
    """Backward-compatible name for normalized numeric quantity extraction."""
    return extract_quantities(text)


def _normalized_quantity(number_text: str, unit_text: str) -> tuple[Decimal, str] | None:
    cardinal = _cardinal_value(number_text)
    try:
        number = Decimal(cardinal if cardinal is not None else number_text.replace(",", "."))
    except InvalidOperation:
        return None
    if not number.is_finite():
        return None
    return number.normalize(), _UNIT_ALIASES.get(unit_text.casefold(), unit_text.casefold())


def _cardinal_value(word: str) -> int | None:
    folded = word.casefold()
    if folded in _CARDINAL_WORDS:
        return _CARDINAL_WORDS[folded]
    if folded in _ORDINAL_NUMBERS:
        return _ORDINAL_NUMBERS[folded]
    compound = _CARDINAL_COMPOUND_RE.fullmatch(folded)
    if compound is None:
        return None
    ones = 1 if compound["ones"] == "een" else _CARDINAL_WORDS[compound["ones"]]
    return ones + _CARDINAL_WORDS[compound["tens"]]


def _identifier_precedes(text: str, number_start: int) -> bool:
    return _IDENTIFIER_PREFIX.search(text[max(0, number_start - 40) : number_start]) is not None


def extract_article_references(text: str) -> frozenset[tuple[str, str | None]]:
    """Return ``(artikel, lid)`` pairs named as "artikel X" or "artikel X, n-de lid".

    The lid is ``None`` when the text names the article without a lid. Labels are
    normalised so ``2:29`` and ``2.29`` compare equal.
    """
    references: set[tuple[str, str | None]] = set()
    for match in _ARTICLE_REFERENCE_RE.finditer(text):
        artikel = _normalize_article_label(match.group("artikel"))
        lid_word = match.group("lid_word")
        lid_number = match.group("lid_direct") or match.group("lid_number")
        lid = _ORDINAL_WORDS.get(lid_word.casefold()) if lid_word else lid_number
        references.add((artikel, lid))
    return frozenset(references)


def _normalize_article_label(label: str) -> str:
    return label.strip().lower().replace(":", ".")


def _unsupported_article_references(
    claim_text: str,
    retained_sources: Sequence[CitationSource],
) -> frozenset[tuple[str, str | None]]:
    """Article references in a claim that no retained source covers.

    A source covers a reference when its ``artikel`` matches and either the claim
    names no lid or the source's ``lid`` matches. A source without an article
    label cannot confirm any reference, and a source without a lid covers every
    lid of that article, because the chunk may hold the whole article. A source
    text that itself refers to the article (and lid, if the claim names one) also
    covers it: the claim then repeats a cross-reference instead of inventing one.
    """
    mentioned = {
        reference
        for source in retained_sources
        for reference in extract_article_references(source.text)
    }
    unsupported: set[tuple[str, str | None]] = set()
    for artikel, lid in extract_article_references(claim_text):
        if (artikel, lid) in mentioned or (
            lid is None and any(artikel == mentioned_artikel for mentioned_artikel, _ in mentioned)
        ):
            continue
        covered = False
        for source in retained_sources:
            if not source.artikel.strip():
                continue
            source_artikel = _normalize_article_label(source.artikel)
            source_lid = (source.lid or "").strip() or None
            if source_artikel != artikel:
                continue
            if lid is None or source_lid is None or source_lid == lid:
                covered = True
                break
        if not covered:
            unsupported.add((artikel, lid))
    return frozenset(unsupported)


def verify_citations(
    claims: Sequence[CitationClaim],
    sources: Mapping[UUID, CitationSource],
    peildatum: date | str,
) -> VerificationResult:
    """Drop claims without known, date-valid, non-repealed supporting sources.

    Every explicit number/quantity pair in a claim must occur in at least one
    retained cited chunk. This is a narrow lexical check, not semantic entailment.
    """
    requested_date = parse_iso_date(peildatum)
    if requested_date is None:
        return VerificationResult(
            verified_claims=(),
            removed_count=len(claims),
            notes=("invalid peildatum; all claims were removed",),
        )

    verified: list[VerifiedClaim] = []
    notes: list[str] = []
    removed = 0
    for point_index, claim in enumerate(claims):
        if not claim.text.strip():
            notes.append(f"point[{point_index}] removed: empty claim text")
            removed += 1
            continue
        if not claim.source_ids:
            notes.append(f"point[{point_index}] removed: no source IDs")
            removed += 1
            continue

        retained_sources: list[CitationSource] = []
        retained_ids: list[UUID] = []
        seen_ids: set[UUID] = set()
        has_unknown_id = False
        for source_id in claim.source_ids:
            if source_id in seen_ids:
                notes.append(f"point[{point_index}] duplicate source ID removed: {source_id}")
                continue
            seen_ids.add(source_id)
            source = sources.get(source_id)
            if source is None:
                notes.append(f"point[{point_index}] unknown source ID removed: {source_id}")
                has_unknown_id = True
                continue
            start = parse_iso_date(source.geldig_vanaf)
            end = parse_iso_date(source.geldig_tot) if source.geldig_tot is not None else None
            if start is None or (source.geldig_tot is not None and end is None):
                notes.append(f"point[{point_index}] invalid source dates: {source_id}")
                continue
            if end is not None and end < start:
                notes.append(f"point[{point_index}] invalid source date range: {source_id}")
                continue
            if (
                source.status.strip().casefold() == "vervallen"
                or source.artikel_status.strip().casefold() == "vervallen"
            ):
                notes.append(f"point[{point_index}] repealed source removed: {source_id}")
                continue
            if requested_date < start or (end is not None and requested_date > end):
                notes.append(f"point[{point_index}] source invalid on peildatum: {source_id}")
                continue
            retained_sources.append(source)
            retained_ids.append(source_id)

        if has_unknown_id:
            notes.append(f"point[{point_index}] removed: at least one source ID was unknown")
            removed += 1
            continue
        if not retained_sources:
            notes.append(f"point[{point_index}] removed: no valid cited sources remain")
            removed += 1
            continue

        asserted_quantities = extract_quantities(claim.text)
        source_quantities = frozenset(
            measurement
            for source in retained_sources
            for measurement in extract_quantities(source.text)
        )
        unsupported = asserted_quantities - source_quantities
        if unsupported:
            formatted = ", ".join(
                f"{_format_decimal(number)} {unit}"
                for number, unit in sorted(unsupported, key=lambda item: (item[1], item[0]))
            )
            notes.append(f"point[{point_index}] removed: unsupported measurements {formatted}")
            removed += 1
            continue

        unsupported_articles = _unsupported_article_references(claim.text, retained_sources)
        if unsupported_articles:
            formatted_articles = ", ".join(
                f"artikel {artikel}" if lid is None else f"artikel {artikel} lid {lid}"
                for artikel, lid in sorted(
                    unsupported_articles, key=lambda item: (item[0], item[1] or "")
                )
            )
            notes.append(
                f"point[{point_index}] removed: unsupported article references {formatted_articles}"
            )
            removed += 1
            continue

        verified.append(VerifiedClaim(point_index, tuple(retained_ids)))

    return VerificationResult(tuple(verified), removed, tuple(notes))


def retrieval_score_below_tau(best_score: float, tau: float) -> bool:
    """Apply the strict retrieval abstention boundary; invalid numeric values fail closed."""
    if not math.isfinite(best_score):
        return True
    if not math.isfinite(tau) or tau < 0:
        raise ValueError("tau must be a finite non-negative number")
    return best_score < tau


def _format_decimal(value: Decimal) -> str:
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered or "0"


__all__ = [
    "CitationClaim",
    "CitationSource",
    "VerificationResult",
    "VerifiedClaim",
    "extract_article_references",
    "extract_measurements",
    "extract_quantities",
    "parse_iso_date",
    "retrieval_score_below_tau",
    "verify_citations",
]
