"""Reviewed procedural guidance. Never represent web instructions as dated BWB law."""

import re
from collections.abc import Sequence
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from wetvia.answer.schema import FollowUpStep, VerifiedAnswer
from wetvia.llm import ChatMessage

type Route = Literal["omgevingsvergunning", "dakkapel", "initiatiefwetsvoorstel"]
type Outcome = Literal["onbekend", "aanvraag", "melding", "geen_aanvraag", "overleg"]
_REVIEWED = date(2026, 12, 13)
_IPLO = "https://iplo.nl/digitaal-stelsel/omgevingsloket/"
_CHECK = _IPLO + "vergunningcheck/"
_APPLY = _IPLO + "animaties/animatie-werkt-aanvragen/"
_DATA = (
    "https://iplo.nl/regelgeving/instrumenten/omgevingsvergunning/"
    "gegevens-aanvraag-omgevingsvergunning/"
)
_RVO = (
    "https://www.tweedekamer.nl/sites/default/files/2026-07/"
    "Alleen%20RvO%20%28juni%202026%29.pdf#page=33"
)
_EXAMPLE = "https://zoek.officielebekendmakingen.nl/kst-36991-"
_PORTAL = "https://omgevingswet.overheid.nl/home"


class GuidanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: Route
    uitkomst: Outcome = "onbekend"
    afgerond: list[str] = Field(default_factory=list, max_length=20)


class Step(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    actie: str
    bron: str
    citaat: str
    document: str | None = None


class Guidance(BaseModel):
    route: Route
    gecontroleerd_op: date
    stappen: list[Step]
    volgende_stap: str | None
    aandachtspunt: str
    loket: str | None


def _step(key: str, action: str, source: str, excerpt: str, document: str | None = None) -> Step:
    return Step(id=key, actie=action, bron=source, citaat=excerpt, document=document)


_BILL = [
    _step(
        "voorstel",
        "Werk als Kamerlid de voorgestelde wettekst uit. Bekijk dit voorbeeld.",
        _EXAMPLE + "2.html",
        "VOORSTEL VAN WET",
        "Voorstel van wet",
    ),
    _step(
        "toelichting",
        "Licht doel en onderbouwing toe in een memorie van toelichting.",
        _EXAMPLE + "3.html",
        "MEMORIE VAN TOELICHTING",
        "Memorie van toelichting",
    ),
    _step(
        "brief",
        "Bekijk de geleidende brief uit hetzelfde dossier als voorbeeld.",
        _EXAMPLE + "1.html",
        "De memorie van toelichting, die het wetsvoorstel vergezelt, bevat de gronden "
        "waarop het rust.",
        "Geleidende brief (voorbeeld)",
    ),
    _step(
        "voorzitter",
        "Stuur het voorstel schriftelijk en ondertekend aan de Voorzitter, alleen of "
        "met andere leden (artikel 9.21).",
        _RVO,
        "Ieder lid kan, alleen of met andere leden, als initiatiefnemer een "
        "initiatiefwetsvoorstel bij de Kamer aanhangig maken door dit schriftelijk en "
        "ondertekend aan de Voorzitter te zenden.",
    ),
    _step(
        "advies",
        "De Kamer hoort eerst de Afdeling advisering van de Raad van State. Bereid "
        "daarna de schriftelijke reactie voor (artikel 9.22).",
        _RVO,
        "De initiatiefnemers zijn verantwoordelijk voor een schriftelijke reactie op "
        "de door de Afdeling advisering uitgebrachte adviezen.",
        "Schriftelijke reactie na advies",
    ),
    _step(
        "commissie",
        "Controleer of advies en reactie openbaar zijn voordat het voorstel naar de "
        "commissie gaat (artikel 9.23).",
        _RVO,
        "Een initiatiefwetsvoorstel wordt pas in handen van een commissie gesteld "
        "nadat het advies van de Afdeling advisering, bedoeld in artikel 9.22, eerste "
        "lid, met de schriftelijke reactie van de initiatiefnemers is openbaar "
        "gemaakt.",
    ),
]
_CHECK_STEP = _step(
    "check",
    "Vul de locatie en werkzaamheden in bij de Vergunningcheck. Wat is de uitkomst per activiteit?",
    _CHECK,
    "Initiatiefnemers kunnen hier controleren of ze onder de Omgevingswet een "
    "idee mogen uitvoeren op een bepaalde locatie.",
)
_DORMER = _step(
    "dak",
    "Controleer voor je dakkapel zowel de technische als de ruimtelijke regels bij de gemeente.",
    "https://iplo.nl/thema/bouw/bouwen-vergunning-melding/dakkapel/",
    "Voor het plaatsen van een dakkapel kan sprake zijn van de technische "
    "bouwactiviteit en de omgevingsplanactiviteit over bouwwerken.",
)
_APPLICATION = [
    _step(
        "project",
        "Kies 'Start aanvraag'. Log als particulier in met DigiD en geef het project "
        "een naam en beschrijving.",
        _APPLY,
        "Als burger logt u in met DigiD.",
    ),
    _step(
        "activiteiten",
        "Controleer de locatie en alle activiteiten. Beantwoord de vragen per activiteit.",
        _APPLY,
        "Heeft u het overzicht gecontroleerd en staan alle activiteiten die u gaat doen erin?",
    ),
    _step(
        "gegevens",
        "Zet naam, adres en een beschrijving van de activiteit klaar voor het loket.",
        _DATA,
        "Dit zijn zaken als naam en adres van de aanvrager en een beschrijving van de "
        "aangevraagde activiteit.",
        "Beschrijving van de activiteit",
    ),
    _step(
        "bijlagen",
        "Bekijk stap 5 'Documenten'. Voeg de daar gevraagde bestanden toe in een "
        "geaccepteerd formaat. Vermijd persoonsgegevens in openbare bijlagen.",
        _APPLY,
        "In deze stap vindt u de documenten die u moet aanleveren. Bij 'Overzicht "
        "bestandsformaten' vindt u de geaccepteerde bestandsformaten.",
        "Bijlagen volgens stap 5 van het Omgevingsloket",
    ),
    _step(
        "contact",
        "Controleer de contactgegevens en bekijk welke verzoeken naar welke overheid gaan.",
        _APPLY,
        "Het is belangrijk dat u nog wel uw contactgegevens invult.",
    ),
    _step(
        "indienen",
        "Controleer de kosten en kies waar mogelijk tussen concept en definitief. "
        "Dien zelf in via het loket.",
        _APPLY,
        "Afhankelijk van uw aanvraag krijgt u nu de keuze om uw verzoek als concept "
        "of definitief in te dienen.",
    ),
    _step(
        "ontvangst",
        "Bewaar de ontvangstbevestiging. Kijk in Mijn Omgevingsloket of je iets moet aanvullen.",
        _APPLY,
        "Als er iets aan uw aanvraag mist of niet klopt wordt u gevraagd dit aan te "
        "vullen in 'Mijn Omgevingsloket'.",
    ),
]


def guidance(request: GuidanceRequest) -> Guidance:
    """Return a stateless checklist. Only the user's reported check result selects a path."""
    bill = request.route == "initiatiefwetsvoorstel"
    if bill:
        if request.uitkomst != "onbekend":
            raise ValueError("Een Vergunningcheck hoort niet bij een initiatiefwetsvoorstel.")
        steps = list(_BILL)
        note = (
            "Voor Tweede Kamerleden. Dossier 36 991 is een voorbeeld. Controleer het actuele "
            "Reglement van Orde en de praktische indieningswijze bij de griffie."
        )
    else:
        steps = ([_DORMER] if request.route == "dakkapel" else []) + [_CHECK_STEP]
        note = (
            "Volg de uitkomst per activiteit. Dit is geen besluit over de vergunningplicht. "
            "De gemeente of het waterschap kan extra gegevens vragen."
        )
        if request.uitkomst in ("onbekend", "aanvraag"):
            if request.uitkomst == "onbekend":
                note += " De stappen na de check gelden alleen als een aanvraag nodig blijkt."
            steps.extend(_APPLICATION)
        elif request.uitkomst == "melding":
            steps.append(
                _step(
                    "melding",
                    "Volg voor deze activiteit de meldingsroute via Aanvragen. Controleer ook de "
                    "overige activiteiten.",
                    _IPLO + "aanvragen-informatie-meldingen-volledig-via/",
                    "Of via het onderdeel Aanvragen direct een vergunning aanvragen, informatie "
                    "aanleveren of een melding doen.",
                )
            )
        elif request.uitkomst == "overleg":
            steps.append(
                _step(
                    "overleg",
                    "Leg de uitkomst en je plan voor aan de gemeente of het waterschap.",
                    _APPLY,
                    "Neem gerust contact op met uw gemeente of waterschap voor hulp.",
                )
            )
        else:
            note += " Controleer of voor andere activiteiten nog een melding of aanvraag nodig is."
    done = set(request.afgerond)
    if done.difference(step.id for step in steps):
        raise ValueError("Een afgeronde stap hoort niet bij deze route.")
    if not bill:
        if request.uitkomst == "onbekend":
            if done.intersection({"check", *(s.id for s in _APPLICATION)}):
                raise ValueError("Geef eerst de uitkomst van de Vergunningcheck door.")
        else:
            done.add("check")
    return Guidance(
        route=request.route,
        gecontroleerd_op=_REVIEWED,
        stappen=steps,
        volgende_stap=next((s.id for s in steps if s.id not in done), None),
        aandachtspunt=note,
        loket=None if bill else _PORTAL,
    )


def _route(text: str) -> Route | None:
    if re.search(r"\b(?:initiatief)?wetsvoorstel(?:len)?\b|\bvoorstel van wet\b", text):
        return "initiatiefwetsvoorstel"
    if re.search(r"\bdakkapel(?:len)?\b", text):
        return "dakkapel"
    if re.search(
        r"\b(?:omgevingsvergunning|omgevingsloket|bouwvergunning|vergunningcheck)\b", text
    ):
        return "omgevingsvergunning"
    return None


def is_legislative_procedure(question: str) -> bool:
    """Distinguish general competence questions from specific files or decisions."""
    text = question.casefold()
    if re.search(r"\b(?:kst-|kamerstuk|ingediend|aangenomen|verworpen|\d{4,}|\d{2} \d{3})", text):
        return False
    return bool(
        re.search(
            r"\b(?:volgens|bepaalt|in|zegt) (?:de |het )?(?:grondwet|reglement van orde|rvotk)\b",
            text,
        )
        or re.search(
            r"\bwie (?:mag|kan|mogen|kunnen) (?:er )?(?:een )?(?:initiatief)?"
            r"wetsvoorstel(?:len)? (?:indienen|aanhangig maken)\b",
            text,
        )
    )


def procedural_answer(
    question: str, as_of: date, history: Sequence[ChatMessage]
) -> VerifiedAnswer | None:
    """Recognize practical questions only. Leave legal merits and status to retrieval."""
    text = question.casefold()
    if is_legislative_procedure(text) or re.search(
        r"\b(?:artikel|art\.|geldt|wanneer|termijn|bezwaar|kosten|ingediend|"
        r"aangenomen|verworpen|welke wetsvoorstellen|kst-|\d{4,})",
        text,
    ):
        return None
    documents = bool(
        re.search(r"\b(?:documenten|stukken|bijlagen|papieren|meesturen|aanleveren)\b", text)
    )
    practical = bool(
        re.search(r"\b(?:hoe|stappenplan|help|begeleid|procedure|stappen)\b", text)
        and re.search(r"aanvrag|aanvraag|vraag .* aan\b|indien|dien .* in\b|aanhangig", text)
    )
    route = _route(text)
    previous = next((m["content"] for m in reversed(history[-12:]) if m["role"] == "user"), "")
    clarification = (
        route in {"dakkapel", "omgevingsvergunning"}
        and bool(re.search(r"\bvergunning\b", previous, re.I))
        and len(text.split()) <= 8
        and not re.search(r"[?]|\b(?:mag|moet|kan|is|wat|waar|wie|waarom)\b", text)
    )
    if not documents and not practical and not clarification:
        return None
    if (
        route is None
        and documents
        and re.search(r"\b(?:daarvoor|daarbij|dan|hiervoor|erbij)\b", text)
    ):
        route = _route(previous.casefold())
    if not route and not re.search(r"\b(?:een |de )?vergunning\b", text):
        return None
    if route is None:
        return VerifiedAnswer(
            status="onzeker",
            peildatum=as_of,
            punten=[],
            vervolgstappen=[],
            samenvatting="Welke vergunning bedoel je en in welke gemeente? Gaat het om "
            "een verbouwing of een evenement?",
            voorbehouden=["Deel hier geen adres, identiteitsbewijs of inloggegevens."],
        )
    guide = guidance(GuidanceRequest(route=route))
    steps = [s for s in guide.stappen if not documents or s.document]
    links = [FollowUpStep.model_validate({"tekst": s.actie, "url": s.bron}) for s in steps]
    if guide.loket:
        links.insert(
            0, FollowUpStep.model_validate({"tekst": "Open het Omgevingsloket", "url": guide.loket})
        )
    return VerifiedAnswer(
        status="onzeker",
        peildatum=as_of,
        punten=[],
        vervolgstappen=links,
        samenvatting=steps[0].actie
        if not documents
        else "Bereid dit voor. " + " · ".join(s.document for s in steps if s.document),
        voorbehouden=[
            guide.aandachtspunt,
            f"Praktische uitleg gecontroleerd op {_REVIEWED.isoformat()}. Geen juridische "
            "beoordeling op de gekozen peildatum.",
        ],
    )
