"""Find public service pages without sending the question or location to a third party."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from wetvia.core import PublicService
from wetvia.retrieval.local import (
    LocalArchiveError,
    LocalDateMismatch,
    UnknownMunicipality,
    _read,
    resolve_municipality,
)


@dataclass(frozen=True)
class Authority:
    soort: str
    organisatie: str
    aantal: int


@dataclass(frozen=True)
class ServiceDirectory:
    peildatum: date
    opgehaald_op: datetime
    gemeenten: dict[str, str]
    organisaties: list[Authority]
    opgenomen: int
    overgeslagen: int


@dataclass(frozen=True)
class ServiceResult:
    peildatum: date
    opgehaald_op: datetime
    gemeente: str | None
    code: str | None
    loketten: list[PublicService]
    totaal: int
    meldingen: list[str]


_IGNORE = frozenset(
    [
        "via",
        "voor",
        "waar",
        "wanneer",
        "welke",
        "moet",
        "mijn",
        "zijn",
        "mogen",
        "nodig",
        "kan",
        "mag",
        "een",
        "het",
        "deze",
        "die",
        "dat",
        "vraag",
        "vragen",
        "hoe",
        "wil",
        "kunnen",
        "jullie",
        "zijn",
        "valt",
        "onder",
        "aanvraag",
        "aanvragen",
        "bijlagen",
        "documenten",
        "aanleveren",
        "moet",
        "aanleveren",
        "meesturen",
        "regelen",
        "wilt",
        "graag",
        "informatie",
        "heb",
        "organiseren",
        "doen",
        "hoe",
        "overheid",
        "gemeente",
        "zoek",
        "zoekterm",
        "mijn",
        "eigen",
        "werken",
        "maken",
        "naam",
        "dien",
        "indienen",
        "plannen",
        "wat",
        "gaat",
        "over",
        "moet",
        "naar",
        "krijg",
        "krijgen",
        "regels",
        "voorwaarden",
        "laat",
        "laten",
        "hebben",
        "mij",
        "wilt",
        "wil",
        "nodig",
        "loket",
        "formulieren",
        "formulier",
    ]
)
# Query expansion only. Official titles/UPL labels outrank short abstracts.
_TOPICS = (
    (
        ("buurtfeest", "straatfeest", "evenement", "festival", "buurtbarbecue", "braderie"),
        ("evenement", "straatfeest", "buurtfeest"),
    ),
    (
        ("kapvergunning", "boom kappen", "bomen kappen", "bomenkap", "boom rooien"),
        ("boom kappen", "bomen kappen", "kapvergunning", "houtopstand", "kappen"),
    ),
    (("parkeervergunning", "bewonersvergunning"), ("parkeervergunning", "bewonersvergunning")),
    (("uitrit", "uitweg", "inrit", "oprit"), ("uitrit", "uitweg", "inrit", "oprit")),
    (
        ("dakkapel", "bouwvergunning", "omgevingsvergunning", "verbouwen", "aanbouw"),
        ("omgevingsvergunning", "bouwvergunning", "verbouwen"),
    ),
    (("paspoort", "reisdocument"), ("paspoort", "reisdocument")),
    (("identiteitskaart", "id-kaart"), ("identiteitskaart", "id-kaart")),
    (("geboorteaangifte", "geboorte aangeven"), ("geboorteaangifte", "geboorte aangeven")),
    (("standplaats", "verkoopwagen", "foodtruck"), ("standplaatsvergunning", "standplaats")),
    (("uitkering", "bijstand"), ("bijstandsuitkering", "bijstand aanvragen")),
    (("afvalcontainer", "grofvuil", "grof vuil"), ("grofvuil", "grof afval")),
    (("rijbewijs",), ("rijbewijs",)),
)


def _keywords(question: str, name: str | None) -> tuple[set[str], set[str]]:
    text = " ".join(question.casefold().split())
    if name:
        text = text.replace(name.casefold(), " ")
    if re.search(r"\b(?:boom|bomen)\b", text) and re.search(r"\b(?:kap|kappen|rooien)\b", text):
        text += " boom kappen"
    topics = {t for triggers, terms in _TOPICS if any(w in text for w in triggers) for t in terms}
    keywords = set(re.findall(r"[^\W\d_]{3,}", text)) - _IGNORE
    if topics or len(keywords) > 1:
        keywords.discard("vergunning")
    return keywords, topics


def _score(entry: PublicService, words: set[str], topics: set[str]) -> int:
    title = entry.titel.casefold()
    labels = " ".join(entry.productnamen).casefold()
    desc = entry.omschrijving.casefold()
    topic = max(
        (8 * (w in title) + 10 * (w in labels) + 2 * (w in desc) for w in topics),
        default=0,
    )
    if topics and not topic:
        return 0
    score = sum(6 * (w in title) + 6 * (w in labels) + (w in desc) for w in words)
    if not topics and score < min(2, len(words)):
        return 0
    if topics and topic >= 8:
        # Prefer the procedure over ancillary products like a power connection.
        if any(t in title for t in ("vergunning", "melding", "organiseren", "aanvragen")):
            score += 4
        if any(
            t in title for t in ("aanpassen", "opzeggen", "wijzigen", "vermissing", "reserveren")
        ) and not any(w in title for w in words - topics):
            score -= 4
        if any(t in title and t not in words for t in ("subsidie", "stroompunt", "afmelden")):
            score -= 18
        if words.intersection({"buurtfeest", "straatfeest", "buurtbarbecue"}):
            if any(t in title for t in ("straatfeest", "buurtfeest", "klein evenement")):
                score += 14
            if "particulier" in entry.doelgroepen:
                score += 3
        if "parkeervergunning" in words and "bewoner" in title and len(words) == 1:
            score += 3
    return max(0, score + topic)


class ServiceArchive:
    """One validated ZIP entry per GM code, one for other public bodies."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def _open(self) -> Iterator[tuple[ZipFile, ServiceDirectory, dict[str, str]]]:
        try:
            with ZipFile(self._path) as archive:
                manifest = json.loads(_read(archive, "index.json"))
                day = date.fromisoformat(manifest["peildatum"])
                collected = datetime.fromisoformat(manifest["opgehaald_op"])
                names = manifest["gemeenten"]
                hashes = manifest["sha256"]
                authorities = [Authority(**row) for row in manifest["organisaties"]]
                n = manifest["rapport"]["opgenomen"]
                skipped = manifest["rapport"]["overgeslagen"]
                if (
                    manifest["schema"] != 1
                    or collected.tzinfo is None
                    or not isinstance(names, dict)
                    or not names
                    or len(names) != len(set(names.values()))
                    or any(
                        not name or not re.fullmatch(r"GM[0-9]{4}", code)
                        for name, code in names.items()
                    )
                    or not isinstance(hashes, dict)
                    or not hashes
                    or set(hashes).difference({"overig", *names.values()})
                    or any(not re.fullmatch(r"[a-f0-9]{64}", digest) for digest in hashes.values())
                    or not n
                    or n != sum(a.aantal for a in authorities)
                    or skipped < 0
                ):
                    raise LocalArchiveError("Ongeldige lokettenindex.")
                yield (
                    archive,
                    ServiceDirectory(day, collected, names, authorities, n, skipped),
                    hashes,
                )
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
            AttributeError,
        ) as exc:
            raise LocalArchiveError("De lokettenindex is niet leesbaar.") from exc

    def directory(self) -> ServiceDirectory:
        with self._open() as (_, directory, _):
            return directory

    def search(
        self,
        query: str,
        as_of: date,
        *,
        municipality: str | None = None,
        authority: str | None = None,
        audience: str | None = None,
        limit: int = 6,
    ) -> ServiceResult:
        if not query.strip() or len(query) > 200 or not 1 <= limit <= 25:
            raise ValueError("Ongeldige zoekvraag.")
        if municipality and authority:
            raise ValueError("Kies een gemeente of een andere organisatie.")
        with self._open() as (archive, directory, hashes):
            if directory.peildatum != as_of:
                raise LocalDateMismatch(f"De lokettenindex heeft peildatum {directory.peildatum}.")
            name = code = None
            if municipality:
                name, code = resolve_municipality(directory.gemeenten, municipality)
            key = code or "overig"
            words, topics = _keywords(query, name)
            ranked = []
            if key in hashes:
                data = _read(archive, key + ".json")
                if hashlib.sha256(data).hexdigest() != hashes[key]:
                    raise LocalArchiveError("De loketpagina's zijn beschadigd.")
                entries = json.loads(data)
                expected = sum(
                    a.aantal
                    for a in directory.organisaties
                    if (a.soort == "Gemeente" and a.organisatie == name)
                    or (not name and a.soort != "Gemeente")
                )
                if not isinstance(entries, list) or len(entries) != expected:
                    raise LocalArchiveError("Onvolledige lokettenindex.")
                for row in entries:
                    row["gewijzigd"] = date.fromisoformat(row["gewijzigd"])
                    row["productnamen"] = tuple(row["productnamen"])
                    row["doelgroepen"] = tuple(row["doelgroepen"])
                    entry = PublicService(**row)
                    if (
                        entry.gewijzigd > as_of
                        or (name and (entry.soort != "Gemeente" or entry.organisatie != name))
                        or (not name and entry.soort == "Gemeente")
                    ):
                        raise LocalArchiveError("Ongeldig werkgebied van het loket.")
                    if authority and entry.organisatie.casefold() != authority.casefold():
                        continue
                    if audience and audience not in entry.doelgroepen:
                        continue
                    score = _score(entry, words, topics)
                    if score:
                        ranked.append((score, entry))
            ranked.sort(key=lambda hit: (-hit[0], hit[1].titel.casefold(), hit[1].url))
            notes = [
                "Verwijzingen uit Samenwerkende Catalogi. Beschrijvingen kunnen zijn ingekort. "
                "Controleer voorwaarden, bijlagen en termijnen op de pagina van de organisatie."
            ]
            if not name:
                notes.append(
                    "Alleen niet-gemeentelijke loketten. Kies voor lokale diensten een gemeente."
                )
            if not ranked:
                notes.append("Geen passend loket in deze selectie. De dienst kan wel bestaan.")
            return ServiceResult(
                as_of,
                directory.opgehaald_op,
                name,
                code,
                [item for _, item in ranked[:limit]],
                len(ranked),
                notes,
            )
