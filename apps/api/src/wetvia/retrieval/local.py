"""Read one municipality at a time from the offline, date-specific CVDR archive."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError


class LocalArchiveError(RuntimeError):
    """The snapshot is absent, malformed or inconsistent."""


class LocalDateMismatch(ValueError):
    """A snapshot is authoritative for its own retrieval date only."""


class UnknownMunicipality(LookupError):
    """Only unambiguous directory names and GM codes are accepted."""


class UnknownLocalSource(LookupError):
    """The requested CVDR version is not in this municipality's snapshot."""


@dataclass(frozen=True)
class LocalSource:
    identifier: str
    gemeente: str
    code: str
    titel: str
    url: str
    vanaf: date
    tot_exclusief: date | None
    gewijzigd: date
    artikelen: int
    categorie: str


@dataclass(frozen=True)
class LocalDirectory:
    peildatum: date
    opgehaald_op: datetime
    gemeenten: dict[str, str]
    regelingen: list[LocalSource]


@dataclass(frozen=True)
class LocalHit:
    bron: LocalSource
    kop: str
    pad: str
    tekst: str
    structuur: str


@dataclass(frozen=True)
class LocalResult:
    peildatum: date
    opgehaald_op: datetime
    gemeente: str
    code: str
    regelingen: list[LocalSource]
    treffers: list[LocalHit]
    totaal: int
    meldingen: list[str]


_ALIASES = {
    "den haag": "'s-gravenhage",
    "den bosch": "'s-hertogenbosch",
    "hengelo (o)": "hengelo",
}
_TOPICS = (
    ("evenement", "buurtfeest", "straatfeest", "braderie", "festival", "buurtbarbecue"),
    ("terras",),
    ("uitweg", "inrit", "uitrit", "oprit"),
    ("standplaats", "verkoopwagen", "foodtruck"),
    (
        "boom kappen",
        "bomen kappen",
        "kapvergunning",
        "houtopstand",
        "vellen",
        "bomenverordening",
        "kapverordening",
    ),
    ("parkeer", "parkeren", "bewonersvergunning"),
    ("marktplaats", "marktvergunning", "marktstandplaats", "weekmarkt", "marktverordening"),
    (
        "huisvestingsvergunning",
        "woningonttrekking",
        "urgentie",
        "urgentieverkl",
        "huisvestingsverordening",
    ),
    ("kamerverhuur", "omzettingsvergunning", "onzelfstandige woonruimte"),
    ("vakantieverhuur", "toeristische verhuur", "bed and breakfast"),
    ("monument", "erfgoed"),
    ("ligplaats", "havenverordening", "liggeld"),
    ("reclame", "uithangbord"),
    ("geluid", "geluidhinder", "muziek"),
    ("collecte", "inzameling", "collecteren"),
    ("horeca", "openbare inrichting", "exploitatievergunning"),
)
# Boost the matching ordinance only for relevant articles. For example, a
# housing ordinance might mention an event in passing. It is not the first
# place to look for an event permit.
_CATEGORY_TERMS = {
    "evenementenverordening": "evenement",
    "bomenverordening": "houtopstand",
    "kapverordening": "houtopstand",
    "parkeerverordening": "parkeer",
    "terrasverordening": "terras",
    "terrassenverordening": "terras",
    "standplaatsenverordening": "standplaats",
    "marktverordening": "marktverordening",
    "erfgoedverordening": "erfgoed",
    "monumentenverordening": "monument",
    "havenverordening": "ligplaats",
    "horecaverordening": "horeca",
    "geluidsverordening": "geluid",
    "reclameverordening": "reclame",
}
_GENERAL = "algemene verordening"
_STOP = frozenset(
    [
        "hoe",
        "welke",
        "wanneer",
        "doen",
        "maken",
        "mag",
        "moet",
        "mijn",
        "voor",
        "wordt",
        "deze",
        "gemeente",
        "daarbij",
        "volgens",
        "nodig",
        "aanvragen",
        "vergunning",
        "vergunningen",
        "aanvraag",
        "geldende",
        "regels",
        "geldt",
        "houden",
        "organiseren",
        "waar",
        "hebben",
        "willen",
        "mogen",
        "krijgen",
        "vereist",
        "vraagt",
        "artikel",
        "plaatselijke",
        "verordening",
    ]
)
_ARTICLE = re.compile(r"\b(?:art\.?|artikel)\s+(\d+(?:[.:]\d+)*[a-z]?)\b", re.I)


def _terms(query: str) -> set[str]:
    value = query.casefold()
    if re.search(r"\b(?:boom|bomen)\b", value) and re.search(
        r"\b(?:kap|kappen|zagen|rooien|omhakken)\b", value
    ):
        value += " boom kappen"
    topics = {alias for group in _TOPICS if any(t in value for t in group) for alias in group}
    plain = set(re.findall(r"[^\W\d_]{4,}", value)) - _STOP
    return topics or plain


def _rank(hit: LocalHit, terms: set[str], numbers: set[str]) -> int:
    category = hit.bron.categorie
    specific = _CATEGORY_TERMS.get(category) in terms or bool(
        category == "huisvestingsverordening"
        and terms.intersection({"huisvestingsvergunning", "kamerverhuur", "vakantieverhuur"})
    )
    if numbers:
        match = _ARTICLE.search(hit.kop)
        if not match or match[1].casefold().replace(".", ":") not in numbers:
            return 0
        return 3 if specific else 2 if category == _GENERAL else 1
    heading, path, text = (s.casefold() for s in (hit.kop, hit.pad, hit.tekst))
    # Never match a generic permit word alone when a specific subject was requested.
    score = sum(8 * (t in heading) + 3 * (t in path) + (t in text) for t in terms)
    if not score:
        return 0
    if specific:
        score += 7
    if any(
        t in heading
        for t in ("melding", "vergunning", "uitzondering", "ontheffing", "verbod", "aanvraag")
    ):
        score += 5
    if any(
        t in heading
        for t in ("begrips", "definitie", "strafbepaling", "overgangsrecht", "inwerkingtreding")
    ):
        score = max(1, score - 6)
    return score


def _read(archive: ZipFile, key: str) -> bytes:
    info = archive.getinfo(key)
    if info.file_size > 8_000_000:
        raise LocalArchiveError("Onverwachte omvang van het gemeentebestand.")
    return archive.read(info)


def _source(row: dict[str, Any], as_of: date, names: dict[str, str]) -> LocalSource:
    identifier = row["identifier"]
    start = date.fromisoformat(row["vanaf"])
    end = date.fromisoformat(row["tot_exclusief"]) if row["tot_exclusief"] else None
    if (
        not re.fullmatch(r"CVDR[0-9]{1,10}_[1-9][0-9]{0,5}", identifier)
        or row["gemeente"] not in names
        or row["code"] != names[row["gemeente"]]
        or not isinstance(row["titel"], str)
        or not row["titel"].strip()
        or type(row["artikelen"]) is not int
        or row["artikelen"] < 0
        or not isinstance(row.get("categorie", "algemene verordening"), str)
        or start > as_of
        or (end is not None and end <= as_of)
    ):
        raise LocalArchiveError("De gemeentelijke bron kon niet worden gecontroleerd.")
    return LocalSource(
        identifier,
        row["gemeente"],
        row["code"],
        row["titel"],
        "https://lokaleregelgeving.overheid.nl/" + identifier.replace("_", "/"),
        start,
        end,
        date.fromisoformat(row["gewijzigd"]),
        row["artikelen"],
        row.get("categorie", "algemene verordening"),
    )


def resolve_municipality(names: dict[str, str], municipality: str) -> tuple[str, str]:
    key = " ".join(municipality.casefold().split())
    key = _ALIASES.get(key, key)
    matches = [(n, c) for n, c in names.items() if key in {n.casefold(), c.casefold()}]
    if len(matches) != 1:
        raise UnknownMunicipality("Kies een gemeente of GM-code uit de gemeentelijst.")
    return matches[0]


def mentioned_municipalities(names: dict[str, str], text: str) -> list[tuple[str, str]]:
    """Match complete names in a locative phrase or as a short single answer."""
    text = " ".join(text.casefold().split()).strip(" .?!,")
    aliases = {name.casefold(): name for name in names}
    aliases.update({code.casefold(): name for name, code in names.items()})
    for key, canonical in _ALIASES.items():
        if canonical in aliases:
            aliases[key] = aliases[canonical]
    found = set()
    locative = r"\b(?:in|bij|van|gemeente|voor|naar|tussen|of|en)\s+"
    if text in aliases:
        name = aliases[text]
        return [(name, names[name])]
    ordered = sorted(aliases, key=len, reverse=True)
    for position in re.finditer(locative, text):
        part = text[position.end() :]
        if part in aliases:
            found.add(aliases[part])
            continue
        for key in ordered:
            if part.startswith(key) and part[len(key) : len(key) + 1] in {
                "",
                " ",
                ",",
                ".",
                "?",
                "!",
            }:
                found.add(aliases[key])
                break
    return [(name, names[name]) for name in sorted(found)]


class LocalArchive:
    """Open per request so a newly published archive is picked up atomically."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def _open(self) -> Iterator[tuple[ZipFile, LocalDirectory, dict[str, str]]]:
        try:
            with ZipFile(self._path) as archive:
                manifest = json.loads(_read(archive, "index.json"))
                day = date.fromisoformat(manifest["peildatum"])
                fetched = datetime.fromisoformat(manifest["opgehaald_op"])
                names = manifest["gemeenten"]
                if (
                    manifest["schema"] != 1
                    or fetched.tzinfo is None
                    or not isinstance(names, dict)
                    or not names
                    or len(names) != len(set(names.values()))
                    or any(
                        not name or not re.fullmatch(r"GM[0-9]{4}", code)
                        for name, code in names.items()
                    )
                ):
                    raise LocalArchiveError("Ongeldige gemeentelijst.")
                entries = manifest["regelingen"]
                sources = [_source(r, day, names) for r in entries]
                hashes = {r["identifier"]: r["sha256"] for r in entries}
                if not sources or len(hashes) != len(sources):
                    raise LocalArchiveError("Geen eenduidige bronnenlijst.")
                yield archive, LocalDirectory(day, fetched, names, sources), hashes
        except (UnknownMunicipality, LocalDateMismatch):
            raise
        except (
            OSError,
            BadZipFile,
            KeyError,
            ValueError,
            TypeError,
            RecursionError,
            ZlibError,
        ) as exc:
            raise LocalArchiveError("Gemeentelijk archief niet leesbaar.") from exc

    def directory(self) -> LocalDirectory:
        with self._open() as (_, directory, _):
            return directory

    def search(
        self,
        municipality: str,
        query: str,
        as_of: date,
        limit: int = 8,
        *,
        identifier: str | None = None,
    ) -> LocalResult:
        if not query.strip() or len(query) > 200 or not 1 <= limit <= 25:
            raise ValueError("Ongeldige zoekopdracht.")
        with self._open() as (archive, directory, hashes):
            if directory.peildatum != as_of:
                raise LocalDateMismatch(
                    f"De gemeentelijke index heeft peildatum {directory.peildatum}."
                )
            name, code = resolve_municipality(directory.gemeenten, municipality)
            sources = [s for s in directory.regelingen if s.code == code]
            if identifier is not None:
                sources = [s for s in sources if s.identifier == identifier]
                if not sources:
                    raise UnknownLocalSource("Deze versie is niet opgenomen voor deze gemeente.")
            elif re.search(r"\b(?:apv|algemene plaatselijke verordening)\b", query, re.I):
                sources = [s for s in sources if s.categorie == _GENERAL]
            terms = _terms(query)
            numbers = {n.casefold().replace(".", ":") for n in _ARTICLE.findall(query)}
            scored = []
            for source in sources:
                payload = _read(archive, source.identifier + ".json")
                if hashlib.sha256(payload).hexdigest() != hashes[source.identifier]:
                    raise LocalArchiveError("De opgeslagen artikelen zijn beschadigd.")
                articles = json.loads(payload)
                if not isinstance(articles, list) or len(articles) != source.artikelen:
                    raise LocalArchiveError("Onvolledige gemeentelijke bron.")
                for article in articles:
                    hit = LocalHit(bron=source, **article)
                    if (
                        not all(isinstance(s, str) for s in (hit.kop, hit.tekst, hit.pad))
                        or not hit.kop
                        or not hit.tekst
                        or hit.structuur not in {"artikel", "alineakop"}
                    ):
                        raise LocalArchiveError("Ongeldig gemeentelijk artikel.")
                    rank = _rank(hit, terms, numbers)
                    if rank:
                        scored.append((rank, hit))
            hits = [h for _, h in sorted(scored, key=lambda x: -x[0])[:limit]]
            notes = [
                "Selectie uit de gemeentelijke verordeningen. Kijk ook naar uitzonderingen, "
                "uitvoeringsregels en het omgevingsplan. De gemeente bepaalt wat je moet aanvragen."
            ]
            if numbers and len({hit.bron.identifier for _, hit in scored}) > 1:
                notes.append(
                    "Dit nummer komt voor in meerdere regelingen. Kies de juiste CVDR-versie."
                )
            if any(not s.artikelen for s in sources):
                notes.append("Van sommige regelingen is alleen de bronlink beschikbaar.")
            if len({s.categorie for s in sources}) < len(sources):
                notes.append(
                    "Meerdere regelingen gevonden. Controleer per bron het toepassingsbereik."
                )
            if not hits:
                notes.append("Geen passende tekst gevonden. Een vergunning kan toch nodig zijn.")
            if any(hit.structuur == "alineakop" for hit in hits):
                notes.append("Alineakoppen herkend. Controleer de indeling in de officiële tekst.")
            return LocalResult(
                as_of, directory.opgehaald_op, name, code, sources, hits, len(scored), notes
            )
