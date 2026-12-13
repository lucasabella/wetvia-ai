"""Conservative routing for practical, municipal questions in ordinary chat."""

import asyncio
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from wetvia.answer.schema import FollowUpStep, VerifiedAnswer
from wetvia.core import named_provision
from wetvia.llm import ChatMessage
from wetvia.retrieval import (
    LocalArchive,
    LocalArchiveError,
    LocalDateMismatch,
    LocalDirectory,
    LocalResult,
    ServiceArchive,
    ServiceDirectory,
    ServiceResult,
    UnknownMunicipality,
    mentioned_municipalities,
)

# Search cues, not decisions about which permits or procedures apply.
_RULES = {
    "buurtfeest": r"buurtfeest|straatfeest|buurtbarbecue",
    "evenementenvergunning": r"evenement(?:en)?(?:vergunning)?|braderie|festival",
    "kapvergunning": (
        r"kapvergunning|bomenkap|(?:boom|bomen).{0,35}(?:kappen|rooien)|kap .{0,16}boom"
    ),
    "terras": r"terras(?:vergunning)?",
    "parkeervergunning": r"parkeervergunning|bewonersvergunning",
    "standplaatsvergunning": r"standplaatsvergunning|foodtruck",
    "uitrit": r"uitrit(?:vergunning)?|inrit(?:vergunning)?|uitweg(?:vergunning)?",
    "collecte": r"collecte(?:vergunning)?|collecteren",
}
_SERVICES = {
    "paspoort": r"paspoort",
    "identiteitskaart": r"identiteitskaart|id-kaart",
    "rijbewijs": r"rijbewijs",
    "geboorteaangifte": r"geboorteaangifte|geboorte aangeven",
    "verhuizing doorgeven": r"verhuizing(?: doorgeven| melden)?|verhuizen",
    "uittreksel brp": r"uittreksel (?:uit de )?(?:brp|basisregistratie personen)",
}
_OTHER_LAW = re.compile(
    r"\b(?:bezwaar|beroep|straf|boete|schadevergoeding|wet|wetsvoorstel|grondwet|"
    r"omgevingswet|awb|artikel|art\.|arrest|uitspraak|provincie|buitenland|ambassade)\b"
)
_PRACTICAL = re.compile(
    r"\b(?:aanvra\w*|verleng\w*|meene\w*|vernieuw\w*|document\w*|bijlage\w*|aanleveren|"
    r"organiseren|meld\w*|loket|regelen|indien\w*|doorgeven|vergunning\w*|vraag .+ aan|nodig)\b"
)
_MORE = re.compile(r"\b(?:documenten|stukken|bijlagen|daarvoor|daarbij|aanleveren|meenemen)\b")


@dataclass(frozen=True)
class MunicipalReply:
    answer: VerifiedAnswer
    regels: LocalResult | None = None
    loketten: ServiceResult | None = None


def _topics(text: str) -> list[str]:
    found = [
        term
        for term, pattern in (_RULES | _SERVICES).items()
        if re.search(rf"\b(?:{pattern})\b", text)
    ]
    if "buurtfeest" in found and "evenementenvergunning" in found:
        found.remove("evenementenvergunning")
    return found


def _clarify(day: date, summary: str, notes: list[str]) -> MunicipalReply:
    return MunicipalReply(
        VerifiedAnswer(
            status="onzeker",
            peildatum=day,
            samenvatting=summary,
            voorbehouden=[*notes, "Deel hier geen adres, identiteitsbewijs of inloggegevens."],
            punten=[],
            vervolgstappen=[],
        )
    )


def _directory(reader: LocalArchive | ServiceArchive) -> LocalDirectory | ServiceDirectory:
    return reader.directory()


async def municipal_answer(
    question: str,
    as_of: date,
    history: Sequence[ChatMessage],
    *,
    archive: LocalArchive | None,
    services: ServiceArchive | None,
) -> MunicipalReply | None:
    """Resolve only a single, clear subject and municipality. Do not send text online."""
    if not (archive or services):
        return None
    text = " ".join(question.casefold().split())
    if _OTHER_LAW.search(text) or named_provision(text):
        return None
    previous = next(
        (m["content"].casefold() for m in reversed(history[-12:]) if m["role"] == "user"), ""
    )
    current_topics = _topics(text)
    topics = current_topics or _topics(previous)
    if len(topics) != 1:
        return None
    topic = topics[0]
    if topic in _SERVICES and (
        services is None or not _PRACTICAL.search(text if current_topics else previous)
    ):
        return None
    if not current_topics and (_OTHER_LAW.search(previous) or len(text) > 160):
        return None
    if (
        current_topics
        and topic in _RULES
        and not (
            _PRACTICAL.search(text)
            or "vergunning" in text
            or "apv" in text
            or len(text.split()) <= 7
        )
    ):
        return None
    notes = []
    directories: list[ServiceArchive | LocalArchive] = []
    if services:
        directories.append(services)
    if archive and topic in _RULES:
        directories.append(archive)
    names = {}
    for reader in directories:
        try:
            directory = await asyncio.to_thread(_directory, reader)
        except LocalArchiveError:
            notes.append("Een lokale index kon niet worden gecontroleerd.")
            continue
        if directory.peildatum == as_of:
            names = directory.gemeenten
            break
        notes.append(f"Een beschikbare momentopname heeft peildatum {directory.peildatum}.")
    if not names:
        if not current_topics:
            return None
        return _clarify(
            as_of,
            "Ik heb voor deze peildatum geen passende lokale gegevens. "
            "Controleer de actuele eisen en bijlagen bij de gemeente.",
            notes,
        )
    places = mentioned_municipalities(names, text)
    if not current_topics:
        # Only an unambiguous answer to a location question or a short document follow-up.
        if not places and _MORE.search(text) and len(text.split()) <= 10:
            if re.search(r"\b(?:voor|bij|over) (?:een |de |mijn |het )?\w+", text):
                return None
            places = mentioned_municipalities(names, previous)
        elif not places or len(text.split()) > 7:
            return None
        else:
            location = re.sub(
                r"^(?:dat is |ik woon |het gaat om )?(?:in |bij )?(?:de )?(?:gemeente )?",
                "",
                text.strip(" .?!,"),
            )
            if mentioned_municipalities(names, location) != places or re.search(
                r"\b(?:in|bij|van|gemeente|voor)\s+", location
            ):
                return None
    if len(places) != 1 or re.search(r"\b(?:niet|behalve) (?:in|bij|voor)\b", text):
        return _clarify(
            as_of,
            "Voor welke gemeente wil je dit regelen? Noem één gemeentenaam of GM-code.",
            notes,
        )
    name, code = places[0]
    local = None
    catalog = None
    if services:
        try:
            catalog = await asyncio.to_thread(
                services.search, topic, as_of, municipality=code, limit=3
            )
            if catalog.gemeente != name:
                raise LocalArchiveError("Gemeentecode wijkt af.")
        except (LocalArchiveError, LocalDateMismatch, UnknownMunicipality):
            catalog = None
            notes.append(
                "Ik kon de loketpagina's voor deze gemeente en peildatum niet controleren."
            )
    if archive and topic in _RULES:
        try:
            local = await asyncio.to_thread(archive.search, code, topic, as_of, 4)
            if local.gemeente != name:
                raise LocalArchiveError("Gemeentecode wijkt af.")
        except (LocalArchiveError, LocalDateMismatch, UnknownMunicipality):
            local = None
            notes.append("Ik kon de plaatselijke regels voor deze peildatum niet controleren.")
    links = []
    if catalog:
        notes.extend(catalog.meldingen)
        for entry in catalog.loketten:
            links.append(FollowUpStep.model_validate({"tekst": entry.titel, "url": entry.url}))
    if local:
        notes.extend(local.meldingen)
        for hit in local.treffers:
            links.append(
                FollowUpStep.model_validate(
                    {
                        "tekst": f"{hit.kop} · {hit.bron.titel}",
                        "url": hit.bron.url,
                    }
                )
            )
    if not links:
        summary = (
            f"Ik vond geen passende pagina voor {name}. Vraag de gemeente om de actuele eisen."
        )
    elif catalog and catalog.loketten:
        summary = (
            f"Bekijk voor {name} eerst de loketpagina die bij je situatie past. "
            "Controleer de voorwaarden, de benodigde documenten en de manier van indienen."
        )
    else:
        summary = (
            f"Ik vond voor {name} lokale bepalingen. Lees ook de uitzonderingen en vraag "
            "de gemeente waar je de aanvraag of melding met bijlagen kunt indienen."
        )
    if topic in _RULES:
        notes.append("Deze selectie beslist niet of een vergunning, melding of vrijstelling geldt.")
    return MunicipalReply(
        VerifiedAnswer(
            status="onzeker",
            peildatum=as_of,
            samenvatting=summary,
            punten=[],
            voorbehouden=list(dict.fromkeys(notes)),
            vervolgstappen=links,
        ),
        local,
        catalog,
    )
