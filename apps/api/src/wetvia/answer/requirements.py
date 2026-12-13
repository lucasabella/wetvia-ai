"""Date-specific application documents, with a stateless, source-bound review list."""

import hashlib
import re
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from wetvia.retrieval import Retriever, SourceDocument

type Activity = Literal[
    "algemeen",
    "technische_bouwactiviteit",
    "omgevingsplanactiviteit",
    "rijksmonument_wijzigen",
    "rijksmonument_slopen",
    "rijksmonument_verplaatsen",
    "rijksmonument_gebruiken",
    "archeologisch_monument",
    "natura_2000",
    "grondwater",
    "ontgronding",
    "ontgronding_rijkswater",
    "spoorweg",
    "kabels_spoorweg",
    "bouwwerk_spoorweg",
    "station_spoorweg",
    "overige_activiteit_spoorweg",
    "lokale_spoorweg",
    "hoogte_luchthaven",
    "lozen_vaartuig",
]

# Reading guides checked against the Omgevingsregeling on 2026-12-13.
# Include scope and exceptions, never infer an activity from a project name.
_REGULATION = "BWBR0045528"
_GENERAL = ("7.1", "7.2", "7.3", "7.4", "7.1a", "7.1b", "7.1c")
_ARTICLES: dict[Activity, tuple[str, ...]] = {
    "algemeen": (),
    "technische_bouwactiviteit": tuple(f"7.{n}" for n in range(5, 22) if n != 12),
    "omgevingsplanactiviteit": ("7.207b",),
    "rijksmonument_wijzigen": ("7.198", "7.203", "7.205"),
    "rijksmonument_slopen": ("7.198", "7.201", "7.205"),
    "rijksmonument_verplaatsen": ("7.198", "7.202", "7.205"),
    "rijksmonument_gebruiken": ("7.198", "7.204"),
    "archeologisch_monument": ("7.198", "7.199", "7.200"),
    "natura_2000": ("7.197h",),
    "grondwater": ("7.206",),
    "ontgronding": ("7.207", "7.162"),
    "ontgronding_rijkswater": ("7.158", "7.162"),
    "spoorweg": ("7.197a",),
    "kabels_spoorweg": ("7.197a", "7.197b"),
    "bouwwerk_spoorweg": ("7.197a", "7.197c"),
    "station_spoorweg": ("7.197a", "7.197d"),
    "overige_activiteit_spoorweg": ("7.197a", "7.197e"),
    "lokale_spoorweg": ("7.197a", "7.197f"),
    "hoogte_luchthaven": ("7.197g",),
    "lozen_vaartuig": ("7.207a", "7.23"),
}


class Requirements(BaseModel):
    activiteit: Activity
    peildatum: date
    bronnen: list[SourceDocument]
    ontbrekende_artikelen: list[str]
    meldingen: list[str]


async def requirements(reader: Retriever, activity: Activity, as_of: date) -> Requirements:
    numbers = _GENERAL + _ARTICLES[activity]
    documents = await reader.articles(_REGULATION, numbers, as_of)
    sources = []
    seen = set()
    for doc in documents:
        meta = doc.metadata
        if (
            meta.bwb_id != _REGULATION
            or meta.artikel not in numbers
            or meta.artikel_status != "geldend"
            or meta.status != "geldend"
            or not meta.geldig_vanaf <= as_of <= (meta.geldig_tot or date.max)
            or not doc.tekst.strip()
            or doc.tekst.strip().casefold() in {"[gereserveerd]", "[vervallen]"}
            or not meta.bron_url.startswith("https://wetten.overheid.nl/")
            or doc.chunk_id in seen
        ):
            continue
        seen.add(doc.chunk_id)
        sources.append(doc)
    sources.sort(key=lambda doc: numbers.index(doc.metadata.artikel))
    present = {doc.metadata.artikel for doc in sources}
    missing = [number for number in numbers if number not in present]
    notes = [
        "Selectie uit de Omgevingsregeling. Controleer het toepassingsbereik, "
        "uitzonderingen, lokale regels en de documenten in het Omgevingsloket. "
        "Deze selectie bepaalt niet of je een vergunning nodig hebt."
    ]
    if missing:
        notes.append(
            "Niet alle geselecteerde artikelen zijn beschikbaar op de peildatum. "
            "Ontbrekende tekst betekent niet dat een vereiste vervalt."
        )
    if activity == "ontgronding":
        notes.append(
            "Gebruik artikel 7.162 hier alleen voor de onderdelen waarin artikel 7.207 "
            "ernaar verwijst. Ontbreekt artikel 7.207, controleer eerst de officiële tekst."
        )
    if activity == "lozen_vaartuig":
        notes.append(
            "Lees artikel 7.23 alleen voor de onderdelen waarnaar artikel 7.207a verwijst."
        )
    if activity == "omgevingsplanactiviteit":
        notes.append(
            "Controleer het omgevingsplan voor jouw locatie. De gemeentelijke verordeningen "
            "geven hiervan geen volledig beeld."
        )
    return Requirements(
        activiteit=activity,
        peildatum=as_of,
        bronnen=sources,
        ontbrekende_artikelen=missing,
        meldingen=notes,
    )


type CheckId = Annotated[str, Field(pattern=r"^[a-f0-9]{24}$")]


class DocumentRequest(BaseModel):
    """Only proof of progress is accepted. No names, addresses or documents."""

    model_config = ConfigDict(extra="forbid")
    activiteit: Activity
    peildatum: date
    bekeken: list[CheckId] = Field(default_factory=list, max_length=128)


class ReviewItem(BaseModel):
    id: CheckId
    bron_id: UUID
    artikel: str
    actie: str
    citaat: str
    bekeken: bool


class DocumentReview(BaseModel):
    selectie: Requirements
    punten: list[ReviewItem]
    volgende_stap: CheckId | None
    toelichting: str


# The first 96 bits of SHA-256 pin each reviewed instruction to the full article
# as read on 2026-12-13. A change (including an exception or negation) disables
# the hint. Never refresh the hash without checking the new text and the advice.
_HINTS = {
    "7.1": ("fe75db4d5a86a522b31db3c8", "Controleer of dit hoofdstuk voor je verzoek geldt."),
    "7.2": ("4025698eaf87bd90344f92e3", "Controleer of de aanvraag onder deze afdeling valt."),
    "7.1a": (
        "4c104753f6b6ef325c366915",
        "Controleer bestandsformaten én de uitzondering in het tweede lid.",
    ),
    "7.1b": (
        "4063aa4c4a82e1a1c3d91989",
        "Gebruik je coördinaten? Controleer het coördinatenstelsel.",
    ),
    "7.1c": (
        "04b31a061f052128394698b3",
        "Lever je bodemonderzoek aan? Controleer de regels en uitzonderingen voor dat bestand.",
    ),
    "7.4": (
        "736a20d754959e5ef4deee16",
        "Geef aan of je anderen hebt betrokken. Zo ja, beschrijf hoe en met welk resultaat.",
    ),
    "7.5": (
        "b8c079d8e461c2e2dc133410",
        "Controleer eerst of deze bouwactiviteit onder de genoemde artikelen valt.",
    ),
    "7.6": ("437baca241544b31a2d3705e", "Zet een opgave van de bouwkosten klaar."),
    "7.16": (
        "e8a5cc26a52480cf5845e69c",
        "Controleer welke gegevens je wanneer mag aanleveren en onder welke voorwaarden.",
    ),
    "7.17": ("f12de346595dea8b9bf9e7fd", "Controleer de maten en de schaal op de tekeningen."),
    "7.18": ("0ccf863375184d57951dfdf3", "Loop de plattegronden, doorsneden en aanzichten na."),
    "7.19": ("a377e85d7b2db44f5790c50e", "Controleer de gegevens bij de berekeningen."),
    "7.20": ("90800ab4dc78b653292be2b0", "Loop de onderdelen van de constructieve berekening na."),
    "7.21": (
        "696a1417f89e65052e9c86d0",
        "Controleer de overige berekeningen, waaronder die voor ventilatie.",
    ),
    "7.198": (
        "2fda02b28a6fe71fe6de6e75",
        "Controleer het monumentnummer, het gebruik, je motivering en de gevolgen.",
    ),
    "7.203": (
        "86960a582bbe13f5b002c82a",
        "Controleer de overzichts- en detailfoto's, tekeningen, "
        "werkomschrijving en eventuele extra rapporten.",
    ),
    "7.206": (
        "1ef290343ef592c8e65f9301",
        "Controleer eerst of de onttrekking onder de genoemde toepassingen valt.",
    ),
    "7.207": (
        "f99059dd819d1bd197ef7aed",
        "Lees voor deze verwijzing alleen de onderdelen a tot en met i, k en l van artikel 7.162.",
    ),
    "7.207a": (
        "deeba48c93405a3f1a2054b2",
        "Lees voor deze verwijzing de onderdelen a, d en h tot en met n van artikel 7.23.",
    ),
    "7.207b": (
        "40eca1df85dda9713b2a26d2",
        "Controleer of je plan binnen het omgevingsplan past en lees het bijbehorende lid.",
    ),
}
_GENERAL_ITEMS = (
    ("een beschrijving van de activiteit", "Beschrijf wat je wilt gaan doen."),
    ("het telefoonnummer van de aanvrager", "Houd je telefoonnummer bij de hand voor het loket."),
    ("de kadastrale aanduiding of coördinaten", "Bepaal hoe je de locatie wilt aanduiden."),
    ("de begrenzing van de locatie", "Geef de grenzen van de locatie aan."),
    ("door een gemachtigde", "Dient een gemachtigde de aanvraag in? Controleer diens gegevens."),
    ("elektronisch wordt ingediend", "Vraag je digitaal aan? Controleer het e-mailadres."),
    ("een voorschrift", "Vraag je om een voorschrift? Controleer welke beschrijving nodig is."),
    (
        "een gelijkwaardige maatregel",
        "Vraag je om een gelijkwaardige maatregel? Controleer de onderbouwing.",
    ),
)


def _instructions(doc: SourceDocument, activity: Activity) -> list[tuple[str, str]]:
    key, text = doc.metadata.artikel, doc.tekst
    revision = hashlib.sha256(text.encode()).hexdigest()[:24]
    if key == "7.3" and revision == "2d517503afa97b7c48f9e9be":
        # Split this known single list only. A changed layout falls back to one full article.
        parts = re.split(r"\n(?=[a-z]\. )", text)
        if len(parts) == 9 and all(
            part.startswith(letter + ". ") and marker in part
            for part, letter, (marker, _) in zip(parts[1:], "abcdefgh", _GENERAL_ITEMS, strict=True)
        ):
            return [
                (action, part.strip())
                for part, (_, action) in zip(parts[1:], _GENERAL_ITEMS, strict=True)
            ]
    if key == "7.23" and activity == "lozen_vaartuig":
        return [("Raadpleeg alleen de onderdelen waarnaar artikel 7.207a verwijst.", text)]
    if key == "7.162" and activity == "ontgronding":
        return [("Raadpleeg alleen de onderdelen waarnaar artikel 7.207 verwijst.", text)]
    hint = _HINTS.get(key)
    if hint and hint[0] == revision:
        return [(hint[1], text)]
    heading = (doc.metadata.opschrift or "").strip("() ")
    return [
        (
            f"Controleer wat voor jou geldt bij '{heading}'."
            if heading
            else "Controleer welke onderdelen voor jou gelden.",
            text,
        )
    ]


async def review_documents(reader: Retriever, request: DocumentRequest) -> DocumentReview:
    selection = await requirements(reader, request.activiteit, request.peildatum)
    seen = set(request.bekeken)
    items = []
    for doc in selection.bronnen:
        for index, (action, quote) in enumerate(_instructions(doc, request.activiteit)):
            fingerprint = (
                f"{request.activiteit}|{request.peildatum}|{doc.chunk_id}|{index}|"
                f"{action}|{doc.tekst}"
            )
            key = hashlib.sha256(fingerprint.encode()).hexdigest()[:24]
            items.append(
                ReviewItem(
                    id=key,
                    bron_id=doc.chunk_id,
                    artikel=doc.metadata.artikel,
                    actie=action,
                    citaat=quote,
                    bekeken=key in seen,
                )
            )
    if len(seen) != len(request.bekeken) or seen.difference(item.id for item in items):
        raise ValueError(
            "Gebruik unieke controlepunten van deze activiteit, bronversie en peildatum."
        )
    return DocumentReview(
        selectie=selection,
        punten=items,
        volgende_stap=next((item.id for item in items if not item.bekeken), None),
        toelichting=(
            "Je kunt per punt bijhouden wat je hebt bekeken. Er is niets ingediend of "
            "op volledigheid beoordeeld. Deel hier geen persoonsgegevens of bestanden. "
            "Controleer de definitieve lijst in het Omgevingsloket."
        ),
    )
