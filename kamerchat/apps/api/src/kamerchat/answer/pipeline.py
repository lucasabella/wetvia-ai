"""Answer-pipeline: van vraag naar een geverifieerd antwoord.

De volgorde is bewust saai en controleerbaar:

1. retrieval (``max_sources * 3`` kandidaten);
2. MMR-achtige selectie terug naar ``max_sources``, maximaal twee per spreker;
3. abstention zonder LLM-call als er niets bruikbaars ligt;
4. prompt bouwen met bronblokken ``[S1]`` … ``[Sn]`` binnen het tokenbudget;
5. ``generate_json`` met het schema van :class:`~kamerchat.answer.schema.AnswerV1`;
6. valideren; onparseerbare of ongeldige JSON wordt ``onzeker``;
7. bronlabels omzetten naar chunk-id's, onbekende labels laten vallen;
8. citaten verifiëren en punten zonder geldige bron verwijderen;
9. ``beantwoord`` zonder punten wordt ``onzeker``.

Stap 7 gebeurt vóór de validatie in stap 6: ``AnswerV1`` eist UUID's, terwijl het
model labels als ``S1`` schrijft. De omzetting is dus nodig om labels niet
onnodig te laten struikelen; de eindcontrole in stap 8 filtert daarna nog een
keer op de bronnen die echt zijn gebruikt.
"""

from __future__ import annotations

import json
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kamerchat.answer.prompts import laad_systeemprompt
from kamerchat.answer.schema import (
    AnswerPoint,
    AnswerStatus,
    AnswerV1,
    Citation,
    VerifiedAnswer,
    answer_v1_json_schema,
)
from kamerchat.citations.verifier import (
    normalizeer,
    verifieer_citaten,
    verwijder_punten_zonder_bron,
)
from kamerchat.llm.ports import ChatMessage, LlmProvider
from kamerchat.retrieval.ports import Filters, Retriever, ScoredChunk, SourceChunk

#: Hoeveel kandidaten we per gewenste bron ophalen.
_KANDIDATEN_FACTOR: Final = 3
#: Nooit meer dan dit aantal chunks van dezelfde spreker in de prompt.
_MAX_PER_SPREKER: Final = 2
#: Aantal meegestuurde gespreksberichten dat we meenemen.
_MAX_GESCHIEDENIS: Final = 6
#: Aantal vervolgvragen dat we bij abstention voorstellen.
_MAX_VERVOLGVRAGEN: Final = 3
#: Gewicht van relevantie tegen redundantie in de MMR-selectie.
_MMR_LAMBDA: Final = 0.7
#: Minimale lengte van een woord dat meetelt in de redundantiescore.
_MIN_WOORDLENGTE: Final = 4

_SAMENVATTING_BUITEN_SCOPE: Final = (
    "Ik kan deze vraag niet beantwoorden met de verslagen van de Tweede Kamer. Kamerchat "
    "doorzoekt alleen de vergaderverslagen vanaf 2013; daarin is hier niets over te vinden."
)
_SAMENVATTING_ONZEKER: Final = (
    "Ik heb wel fragmenten gevonden, maar die sluiten niet goed genoeg aan op de vraag om er "
    "een betrouwbaar antwoord op te baseren. Misschien bedoelde je een van de bronnen hieronder."
)
_SAMENVATTING_GEEN_ANTWOORD: Final = (
    "De bronnen zijn gevonden, maar ik kon er geen betrouwbaar antwoord uit samenstellen. "
    "Hieronder staan de gebruikte fragmenten."
)
_SAMENVATTING_GEEN_PUNTEN: Final = (
    "Een betrouwbaar antwoord op deze vraag kan ik niet geven: geen van de voorgestelde "
    "beweringen bleek door de bronnen gedekt."
)
_VOORBEHOUD_ONTDICHT: Final = (
    "Een of meer beweringen zijn weggelaten omdat de bron ze niet bevestigde."
)


@dataclass(frozen=True, slots=True)
class BronContext:
    """De bronblokken voor de prompt plus de mapping label → chunk-id."""

    tekst: str
    bronnen: tuple[SourceChunk, ...]
    label_naar_id: Mapping[str, UUID]


class AnswerPipeline:
    """Retrieval, generatie en citatieverificatie in één aanroep."""

    def __init__(
        self,
        retriever: Retriever,
        llm: LlmProvider,
        *,
        max_sources: int = 8,
        abstention_tau: float = 0.62,
        max_source_tokens: int = 8000,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> None:
        """Bouw de pipeline met een retriever en een LLM-provider."""
        if max_sources < 1:
            raise ValueError("max_sources moet minstens 1 zijn")
        if max_source_tokens < 1:
            raise ValueError("max_source_tokens moet groter dan 0 zijn")
        self._retriever = retriever
        self._llm = llm
        self._max_sources = max_sources
        self._abstention_tau = abstention_tau
        self._max_source_tokens = max_source_tokens
        self._temperature = temperature
        self._max_tokens = max_tokens

    @property
    def max_sources(self) -> int:
        """Hoeveel bronnen er hoogstens meegaan in de prompt."""
        return self._max_sources

    async def answer(
        self,
        vraag: str,
        *,
        filters: Filters | None = None,
        geschiedenis: Sequence[ChatMessage] = (),
    ) -> VerifiedAnswer:
        """Beantwoord ``vraag`` met bronnen en gecontroleerde citaten."""
        schone_vraag = " ".join(vraag.split())
        if not schone_vraag:
            raise ValueError("De vraag is leeg")

        # Stap 1: retrieval.
        kandidaten = await self._retriever.search(
            schone_vraag, k=self._max_sources * _KANDIDATEN_FACTOR, filters=filters
        )

        # Stap 2: MMR-achtige selectie en het tokenbudget.
        gekozen = selecteer_bronnen(kandidaten, self._max_sources)
        context = bouw_broncontext(gekozen, self._max_source_tokens)

        # Stap 3: abstention, zonder LLM-call. Zonder top_cosine (bijvoorbeeld een
        # retriever zonder vectorrank) valt er niets te drempelen en gaan we door.
        top_cosine = hoogste_top_cosine(kandidaten)
        if not context.bronnen:
            return _abstention(
                status="buiten_scope",
                samenvatting=_SAMENVATTING_BUITEN_SCOPE,
                bronnen=(),
                notes=["Geen bronnen gevonden; er is geen LLM-call gedaan."],
            )
        if top_cosine is not None and top_cosine < self._abstention_tau:
            return _abstention(
                status="onzeker",
                samenvatting=_SAMENVATTING_ONZEKER,
                bronnen=context.bronnen,
                notes=[
                    f"Geen LLM-call: de hoogste top_cosine ({top_cosine:.3f}) ligt onder de "
                    f"drempel ({self._abstention_tau:.3f})."
                ],
                voorbehouden=[
                    "De gevonden fragmenten sluiten te zwak aan op de vraag om er een "
                    "uitspraak op te baseren."
                ],
            )

        # Stap 4 en 5: prompt bouwen en laten genereren.
        berichten = bouw_berichten(schone_vraag, context, geschiedenis)
        ruwe_json = await self._llm.generate_json(
            berichten,
            schema=answer_v1_json_schema(),
            temperature=self._temperature,
            max_tokens=self._max_tokens,
        )

        # Stap 6 en 7: valideren en de S-labels omzetten naar chunk-id's.
        antwoord, notes = _parseer_antwoord(ruwe_json, label_naar_id=context.label_naar_id)

        if antwoord is None:
            return _abstention(
                status="onzeker",
                samenvatting=_SAMENVATTING_GEEN_ANTWOORD,
                bronnen=context.bronnen,
                notes=notes,
                voorbehouden=[_VOORBEHOUD_ONTDICHT],
            )

        # Stap 8: citaten verifiëren en punten zonder bron verwijderen.
        bronnen_map = {bron.chunk_id: bron for bron in context.bronnen}
        citaten, citaat_notes = verifieer_citaten(antwoord.citaten, bronnen_map)
        punten, punt_notes = verwijder_punten_zonder_bron(antwoord.punten, set(bronnen_map))
        notes.extend(citaat_notes)
        notes.extend(punt_notes)

        status: AnswerStatus = antwoord.status
        samenvatting = antwoord.samenvatting
        voorbehouden = list(antwoord.voorbehouden)
        if len(punten) < len(antwoord.punten) or len(citaten) < len(antwoord.citaten):
            voorbehouden.append(_VOORBEHOUD_ONTDICHT)

        # Stap 9: een 'beantwoord' zonder punten is geen antwoord.
        if status == "beantwoord" and not punten:
            status = "onzeker"
            samenvatting = _SAMENVATTING_GEEN_PUNTEN
            notes.append(
                "Er bleven geen punten over die de bronnen dekken; het antwoord is als onzeker "
                "gemarkeerd."
            )

        voorbehouden.extend(voorbehouden_uit_bronnen(context.bronnen))

        return VerifiedAnswer(
            status=status,
            samenvatting=samenvatting,
            punten=punten,
            citaten=citaten,
            voorbehouden=_opgeschoond(voorbehouden),
            vervolgvragen=antwoord.vervolgvragen,
            bronnen=list(context.bronnen),
            verifier_notes=notes,
        )


def selecteer_bronnen(
    kandidaten: Sequence[ScoredChunk],
    max_sources: int,
    *,
    max_per_spreker: int = _MAX_PER_SPREKER,
    lambda_: float = _MMR_LAMBDA,
) -> list[ScoredChunk]:
    """Kies gevarieerde bronnen: relevantie min redundantie, max twee per spreker.

    Dit is MMR zonder embeddings: de redundantie tussen twee chunks is de
    Jaccard-oversnijding van hun woordverzamelingen. Zo voorkomen we dat acht
    stukken uit dezelfde spreekbeurt de context vullen.
    """
    if max_sources <= 0:
        return []
    hoogste = max((kandidaat.score for kandidaat in kandidaten), default=0.0)
    woorden = {
        kandidaat.source.chunk_id: _woordset(kandidaat.source.tekst) for kandidaat in kandidaten
    }
    rest = list(kandidaten)
    gekozen: list[ScoredChunk] = []
    per_spreker: dict[str, int] = {}

    while rest and len(gekozen) < max_sources:
        beste: ScoredChunk | None = None
        beste_score = -math.inf
        for kandidaat in rest:
            spreker = _spreker_sleutel(kandidaat.source)
            if per_spreker.get(spreker, 0) >= max_per_spreker:
                continue
            relevantie = _relatieve_score(kandidaat.score, hoogste)
            redundantie = max(
                (
                    _jaccard(woorden[kandidaat.source.chunk_id], woorden[eerder.source.chunk_id])
                    for eerder in gekozen
                ),
                default=0.0,
            )
            score = lambda_ * relevantie - (1 - lambda_) * redundantie
            if score > beste_score:
                beste, beste_score = kandidaat, score
        if beste is None:
            break
        gekozen.append(beste)
        rest.remove(beste)
        spreker = _spreker_sleutel(beste.source)
        per_spreker[spreker] = per_spreker.get(spreker, 0) + 1
    return gekozen


def bouw_broncontext(gekozen: Sequence[ScoredChunk], max_source_tokens: int) -> BronContext:
    """Zet de gekozen chunks om in gelabelde bronblokken binnen het tokenbudget.

    De eerste bron gaat er altijd in, ook als hij alleen al boven het budget valt:
    een antwoord zonder enige bron is erger dan een prompt die iets te groot is.
    """
    blokken: list[str] = []
    bronnen: list[SourceChunk] = []
    label_naar_id: dict[str, UUID] = {}
    gebruikt = 0
    for nummer, kandidaat in enumerate(gekozen, start=1):
        label = f"S{nummer}"
        blok = bouw_bronblok(label, kandidaat.source)
        tokens = schat_tokens(blok)
        if bronnen and gebruikt + tokens > max_source_tokens:
            break
        blokken.append(blok)
        bronnen.append(kandidaat.source)
        label_naar_id[label] = kandidaat.source.chunk_id
        gebruikt += tokens
    return BronContext(
        tekst="\n\n".join(blokken), bronnen=tuple(bronnen), label_naar_id=label_naar_id
    )


def bouw_bronblok(label: str, source: SourceChunk) -> str:
    """Render één bronblok: label, bron-id, metadata en dan de tekst."""
    meta = source.metadata
    tijd = meta.tijd_begin.strftime("%H:%M") if meta.tijd_begin is not None else "onbekend"
    agendapunt = meta.agendapunt_onderwerp or meta.agendapunt_titel or "onbekend"
    regels = [
        f"[{label}] bron-id: {source.chunk_id}",
        f"spreker: {meta.spreker_naam or 'onbekend'}",
        f"fractie: {meta.spreker_fractie or 'onbekend'}",
        f"datum: {meta.datum.isoformat()}",
        f"vergadering: {meta.vergadering_titel} ({meta.vergadering_soort})",
        f"agendapunt: {agendapunt}",
        f"tijd: {tijd}",
        f"publicatiestatus: {meta.publicatiestatus}",
        "tekst:",
        source.tekst.strip(),
    ]
    return "\n".join(regels)


def bouw_berichten(
    vraag: str, context: BronContext, geschiedenis: Sequence[ChatMessage] = ()
) -> list[ChatMessage]:
    """Bouw de chatberichten: systeemprompt, recente geschiedenis, vraag plus bronnen."""
    berichten: list[ChatMessage] = [ChatMessage(role="system", content=laad_systeemprompt())]
    for bericht in geschiedenis[-_MAX_GESCHIEDENIS:]:
        # Een systeembericht uit de client mag de onze niet overschrijven.
        if bericht.role == "system":
            continue
        berichten.append(bericht)
    berichten.append(
        ChatMessage(
            role="user",
            content=(
                f"Vraag: {vraag}\n\n"
                f"Bronblokken ({len(context.bronnen)}):\n\n{context.tekst}\n\n"
                "Antwoord met één JSON-object volgens het schema."
            ),
        )
    )
    return berichten


def vervolgvragen_uit_bronnen(
    bronnen: Sequence[SourceChunk], *, max_vragen: int = _MAX_VERVOLGVRAGEN
) -> list[str]:
    """Stel vervolgvragen voor op basis van de gevonden bronnen."""
    vragen: list[str] = []
    for bron in bronnen:
        meta = bron.metadata
        if meta.spreker_naam:
            fractie = f" ({meta.spreker_fractie})" if meta.spreker_fractie else ""
            vraag = f"Wat zei {meta.spreker_naam}{fractie} in {meta.vergadering_titel}?"
        else:
            vraag = f"Wat stond er op de agenda van {meta.vergadering_titel}?"
        if vraag not in vragen:
            vragen.append(vraag)
        if len(vragen) >= max_vragen:
            break
    return vragen


def voorbehouden_uit_bronnen(bronnen: Sequence[SourceChunk]) -> list[str]:
    """Meld het als een gebruikte bron niet gecorrigeerd is."""
    statussen = {bron.metadata.publicatiestatus.strip().casefold() for bron in bronnen}
    voorbehouden: list[str] = []
    if "ongecorrigeerd" in statussen:
        voorbehouden.append("Het verslag van deze vergadering is ongecorrigeerd.")
    if "casco" in statussen:
        voorbehouden.append(
            "Het verslag van deze vergadering is een casco-versie en nog niet gecontroleerd."
        )
    return voorbehouden


def hoogste_top_cosine(kandidaten: Sequence[ScoredChunk]) -> float | None:
    """De hoogste ``top_cosine`` van de kandidaten, of ``None`` als niemand hem zet."""
    waarden = [kandidaat.top_cosine for kandidaat in kandidaten if kandidaat.top_cosine is not None]
    return max(waarden) if waarden else None


def schat_tokens(tekst: str) -> int:
    """Grove tokenschatting: één token per drie utf-8-bytes."""
    return (len(tekst.encode("utf-8")) + 2) // 3


def _abstention(
    *,
    status: AnswerStatus,
    samenvatting: str,
    bronnen: Sequence[SourceChunk],
    notes: Sequence[str] = (),
    voorbehouden: Sequence[str] = (),
) -> VerifiedAnswer:
    """Een eerlijk antwoord zonder beweringen, met de gevonden bronnen erbij."""
    return VerifiedAnswer(
        status=status,
        samenvatting=samenvatting,
        punten=[],
        citaten=[],
        voorbehouden=_opgeschoond(voorbehouden),
        vervolgvragen=vervolgvragen_uit_bronnen(bronnen),
        bronnen=list(bronnen),
        verifier_notes=list(notes),
    )


class _RuwPunt(BaseModel):
    """Eén punt zoals het model het teruggaf; de bronverwijzingen zijn nog strings."""

    model_config = ConfigDict(extra="ignore")

    tekst: str = ""
    bron_ids: list[str] = Field(default_factory=list)


class _RuwCitaat(BaseModel):
    """Eén citaat zoals het model het teruggaf."""

    model_config = ConfigDict(extra="ignore")

    bron_id: str = ""
    quote: str = ""


class _RuwAntwoord(BaseModel):
    """Het antwoord zoals het model het teruggaf, vóór de strenge controle.

    Bewust soepel (``extra='ignore'``, strings in plaats van UUID's): het model
    mag een veld vergeten of een label schrijven, zolang wij het maar kunnen
    controleren. Wat overblijft gaat alsnog door :class:`AnswerV1`.
    """

    model_config = ConfigDict(extra="ignore")

    status: AnswerStatus
    samenvatting: str = ""
    punten: list[_RuwPunt] = Field(default_factory=list)
    citaten: list[_RuwCitaat] = Field(default_factory=list)
    voorbehouden: list[str] = Field(default_factory=list)
    vervolgvragen: list[str] = Field(default_factory=list)


def _parseer_antwoord(
    ruwe_json: str, *, label_naar_id: Mapping[str, UUID]
) -> tuple[AnswerV1 | None, list[str]]:
    """Zet de ruwe LLM-output om naar een gevalideerd antwoord.

    Retourneert ``None`` plus de notities als het antwoord niet te gebruiken is;
    de aanroeper maakt daar dan een ``onzeker`` antwoord van.
    """
    notes: list[str] = []
    try:
        payload = json.loads(ruwe_json)
    except (TypeError, ValueError):
        return None, ["Het model gaf geen geldige JSON; het antwoord is als onzeker gemarkeerd."]

    try:
        ruw = _RuwAntwoord.model_validate(payload)
    except ValidationError as fout:
        notes.append(_schema_notitie(fout))
        return None, notes

    punten, punt_notes = _naar_punten(ruw.punten, label_naar_id)
    citaten, citaat_notes = _naar_citaten(ruw.citaten, label_naar_id)
    notes.extend(punt_notes)
    notes.extend(citaat_notes)

    status: AnswerStatus = ruw.status
    samenvatting = ruw.samenvatting
    if status == "beantwoord" and not punten:
        # Het model claimde een antwoord, maar geen enkel punt houdt stand. Dan
        # mag ook de samenvatting die op die punten leunt niet blijven staan.
        status = "onzeker"
        samenvatting = _SAMENVATTING_GEEN_PUNTEN
        notes.append(
            "Het model gaf status 'beantwoord' zonder bruikbare punten; het antwoord is als "
            "onzeker gemarkeerd."
        )

    try:
        antwoord = AnswerV1(
            status=status,
            samenvatting=samenvatting,
            punten=punten,
            citaten=citaten,
            voorbehouden=_opgeschoond(ruw.voorbehouden),
            vervolgvragen=_opgeschoond(ruw.vervolgvragen),
        )
    except ValidationError as fout:
        notes.append(_schema_notitie(fout))
        return None, notes
    return antwoord, notes


def _naar_punten(
    ruwe_punten: Sequence[_RuwPunt], label_naar_id: Mapping[str, UUID]
) -> tuple[list[AnswerPoint], list[str]]:
    """Zet ruwe punten om; onbruikbare punten verdwijnen met een notitie."""
    punten: list[AnswerPoint] = []
    notes: list[str] = []
    for nummer, ruw in enumerate(ruwe_punten, start=1):
        ids, onbekend = _los_bronverwijzingen_op([*ruw.bron_ids], label_naar_id)
        for verwijzing in onbekend:
            notes.append(
                f"Punt {nummer}: bronverwijzing '{verwijzing}' hoort niet bij de meegestuurde "
                "bronnen en is geschrapt."
            )
        if not ids:
            notes.append(f"Punt {nummer} is vervallen: er bleef geen geldige bronverwijzing over.")
            continue
        try:
            punten.append(AnswerPoint(tekst=ruw.tekst, bron_ids=ids))
        except ValidationError as fout:
            notes.append(f"Punt {nummer} is vervallen: {_eerste_fout(fout)}.")
    return punten, notes


def _naar_citaten(
    ruwe_citaten: Sequence[_RuwCitaat], label_naar_id: Mapping[str, UUID]
) -> tuple[list[Citation], list[str]]:
    """Zet ruwe citaten om; onbruikbare citaten verdwijnen met een notitie."""
    citaten: list[Citation] = []
    notes: list[str] = []
    for nummer, ruw in enumerate(ruwe_citaten, start=1):
        ids, onbekend = _los_bronverwijzingen_op([ruw.bron_id], label_naar_id)
        for verwijzing in onbekend:
            notes.append(
                f"Citaat {nummer}: bronverwijzing '{verwijzing}' hoort niet bij de meegestuurde "
                "bronnen en is geschrapt."
            )
        if not ids:
            notes.append(
                f"Citaat {nummer} is vervallen: er bleef geen geldige bronverwijzing over."
            )
            continue
        try:
            citaten.append(Citation(bron_id=ids[0], quote=ruw.quote))
        except ValidationError as fout:
            notes.append(f"Citaat {nummer} is vervallen: {_eerste_fout(fout)}.")
    return citaten, notes


def _los_bronverwijzingen_op(
    verwijzingen: Collection[str], label_naar_id: Mapping[str, UUID]
) -> tuple[list[UUID], list[str]]:
    """Vertaal labels (``S1``, ``[s2]``) en UUID's naar chunk-id's.

    Alles wat niet te herleiden is, komt in de tweede lijst terecht zodat de
    aanroeper er een notitie van kan maken. Dubbele verwijzingen worden
    samengevoegd.
    """
    geldige_ids = set(label_naar_id.values())
    ids: list[UUID] = []
    onbekend: list[str] = []
    for verwijzing in verwijzingen:
        schoon = verwijzing.strip()
        if not schoon:
            continue
        bron_id = label_naar_id.get(schoon.strip("[]").strip().upper())
        if bron_id is None:
            try:
                kandidaat = UUID(schoon)
            except ValueError:
                onbekend.append(schoon)
                continue
            if kandidaat not in geldige_ids:
                onbekend.append(schoon)
                continue
            bron_id = kandidaat
        if bron_id not in ids:
            ids.append(bron_id)
    return ids, onbekend


def _schema_notitie(fout: ValidationError) -> str:
    """Nederlandse notitie bij een schending van het antwoordcontract."""
    return (
        f"Het antwoord van het model voldeed niet aan het schema ({_eerste_fout(fout)}); "
        "het antwoord is als onzeker gemarkeerd."
    )


def _eerste_fout(fout: ValidationError) -> str:
    """De eerste fout uit een pydantic-``ValidationError``, kort samengevat."""
    fouten = fout.errors()
    if not fouten:
        return "onbekende validatiefout"
    eerste = fouten[0]
    locatie = ".".join(str(deel) for deel in eerste["loc"])
    return f"{locatie or '(root)'}: {eerste['msg']}"


def _spreker_sleutel(source: SourceChunk) -> str:
    """Sleutel om chunks per spreker te groeperen."""
    naam = (source.metadata.spreker_naam or "").strip()
    return naam.casefold() if naam else "onbekend"


def _woordset(tekst: str) -> set[str]:
    """Woordverzameling voor de redundantiescore."""
    return {woord for woord in normalizeer(tekst).split() if len(woord) >= _MIN_WOORDLENGTE}


def _jaccard(links: set[str], rechts: set[str]) -> float:
    """Jaccard-oversnijding van twee woordverzamelingen."""
    if not links or not rechts:
        return 0.0
    return len(links & rechts) / len(links | rechts)


def _relatieve_score(score: float, hoogste: float) -> float:
    """Schaal een score naar [0, 1] ten opzichte van de beste kandidaat."""
    if hoogste <= 0:
        return 0.0
    return max(0.0, min(1.0, score / hoogste))


def _opgeschoond(waarden: Sequence[str]) -> list[str]:
    """Strip, gooi lege regels weg en haal duplicaten eruit (volgorde blijft)."""
    schoon: list[str] = []
    for waarde in waarden:
        tekst = " ".join(str(waarde).split())
        if tekst and tekst not in schoon:
            schoon.append(tekst)
    return schoon


__all__ = [
    "AnswerPipeline",
    "BronContext",
    "bouw_berichten",
    "bouw_bronblok",
    "bouw_broncontext",
    "hoogste_top_cosine",
    "schat_tokens",
    "selecteer_bronnen",
    "vervolgvragen_uit_bronnen",
]
