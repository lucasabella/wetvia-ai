"""Explicit, per-action online access, separate from ordinary chat and its history."""

from typing import Protocol

from fastapi import APIRouter, HTTPException, Request, Response

from nl_wetten_ingest import (
    Dossier,
    KamerClient,
    PublicationError,
    VoorstellenPagina,
    dossier,
    voorstellen,
)
from wetvia.answer import Guidance, GuidanceRequest, ResearchPipeline, ResearchResult, guidance
from wetvia.api.schemas import (
    AnalysePaper,
    ChatMode,
    DossierRequest,
    ModelList,
    PaperLink,
    SearchPapers,
    VoorstellenRequest,
)

router = APIRouter(prefix="/api", tags=["research"])


class Catalog(Protocol):
    @property
    def model(self) -> str: ...

    async def available(self) -> list[str]: ...


@router.get("/models/{mode}")
async def models(mode: ChatMode, request: Request, response: Response) -> ModelList:
    response.headers["Cache-Control"] = "no-store"
    catalog: Catalog | None = request.app.state.catalogs.get(mode)
    if not catalog:
        raise HTTPException(503, "Deze modus is niet ingesteld.")
    try:
        return ModelList(configured=catalog.model, models=await catalog.available())
    except Exception as exc:
        raise HTTPException(502, "De modellenlijst is niet bereikbaar.") from exc


def _client(request: Request) -> KamerClient:
    client: KamerClient | None = request.app.state.kamer
    if client is None:
        raise HTTPException(503, "Online onderzoek is uitgeschakeld.")
    return client


@router.post("/kamer/zoeken")
async def search_papers(body: SearchPapers, request: Request) -> list[PaperLink]:
    try:
        records = await _client(request).find(
            body.zoekterm,
            body.peildatum,
            bills_only=body.alleen_voorstellen,
        )
    except PublicationError as exc:
        raise HTTPException(502, "Online zoeken bij Overheid.nl is mislukt.") from exc
    except ValueError as exc:
        raise HTTPException(422, "Ongeldige zoekterm.") from exc
    return [
        PaperLink(
            identifier=r.identifier, titel=r.title, soort=r.kind, datum=r.published, url=r.url
        )
        for r in records
    ]


@router.post("/kamer/dossier")
async def read_dossier(body: DossierRequest, request: Request, response: Response) -> Dossier:
    """Load public records only. No chat, model, or cloud credentials required."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return await dossier(_client(request), body.identifier, body.peildatum)
    except PublicationError as exc:
        raise HTTPException(502, "De online publicaties zijn niet bereikbaar.") from exc
    except LookupError as exc:
        raise HTTPException(404, "Dit stuk ontbreekt op deze peildatum.") from exc


@router.post("/kamer/analyse")
async def analyse_paper(body: AnalysePaper, request: Request, response: Response) -> ResearchResult:
    response.headers["Cache-Control"] = "no-store"
    if body.mode == "cloud" and not body.cloud_toestemming:
        raise HTTPException(403, "Bevestig eerst de cloudverwerking.")
    pipeline: ResearchPipeline | None = request.app.state.research_pipelines.get(body.mode)
    if pipeline is None:
        raise HTTPException(503, "Deze modus is niet ingesteld.")
    try:
        papers = await _client(request).papers(body.identifier, body.peildatum)
    except PublicationError as exc:
        raise HTTPException(502, "Online ophalen van de publicatietekst is mislukt.") from exc
    if body.taak == "dossier":
        graph = await read_dossier(body, request, response)
    else:
        graph = None
    try:
        return await pipeline.analyse(papers, body.vraag, body.peildatum, body.taak, graph=graph)
    except Exception as exc:
        raise HTTPException(502, "Online gezocht, maar de analyse is mislukt.") from exc


@router.post("/kamer/voorstellen")
async def list_bills(
    body: VoorstellenRequest, request: Request, response: Response
) -> VoorstellenPagina:
    """Ontvangen voorstellen volgens de huidige TK-registratie, zonder behandelstatus.

    De periode betreft de ontvangstdatum in Nederland. Een Kamerstuknummer is een
    zoekingang voor dossieronderzoek, geen bevestiging van publicatie bij KOOP.
    """
    response.headers["Cache-Control"] = "no-store"
    return await load_bills(body, _client(request))


async def load_bills(body: VoorstellenRequest, client: KamerClient | None) -> VoorstellenPagina:
    if client is None:
        raise HTTPException(503, "Online onderzoek is uitgeschakeld.")
    try:
        return await voorstellen(
            client,
            body.vanaf,
            body.peildatum,
            offset=body.offset,
            limit=body.aantal,
            initiatives_only=body.alleen_initiatief,
        )
    except ValueError as exc:
        raise HTTPException(422, "Kies een geldige periode van maximaal 366 dagen.") from exc
    except PublicationError as exc:
        raise HTTPException(502, "De registratie van de Tweede Kamer is niet beschikbaar.") from exc


@router.post("/stappenplan")
async def checklist(body: GuidanceRequest, response: Response) -> Guidance:
    """Praktische checklist zonder opslag, model of netwerkverkeer."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return guidance(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
