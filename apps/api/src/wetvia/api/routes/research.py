"""Explicit, per-action online access, separate from ordinary chat and its history."""

from datetime import date
from typing import Literal, Protocol

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from nl_wetten_ingest import KamerClient, PublicationError
from wetvia.answer import ResearchPipeline, ResearchResult, Task
from wetvia.api.schemas.chat import ChatMode

router = APIRouter(prefix="/api", tags=["research"])


class Catalog(Protocol):
    @property
    def model(self) -> str: ...

    async def available(self) -> list[str]: ...


class ModelList(BaseModel):
    configured: str
    models: list[str]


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


class OnlineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    internet: Literal[True]
    peildatum: date


class SearchPapers(OnlineRequest):
    zoekterm: str = Field(min_length=2, max_length=80, pattern=r"^[\w -]+$")
    alleen_voorstellen: bool = True


class AnalysePaper(OnlineRequest):
    identifier: str = Field(pattern=r"^kst-[0-9]{5}-[1-9][0-9]{0,3}$")
    vraag: str = Field(min_length=1, max_length=2000)
    taak: Task
    mode: ChatMode
    cloud_toestemming: bool = False


class PaperLink(BaseModel):
    identifier: str
    titel: str
    soort: str
    datum: date
    url: str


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
    try:
        return await pipeline.analyse(papers, body.vraag, body.peildatum, body.taak)
    except Exception as exc:
        raise HTTPException(502, "Online gezocht, maar de analyse is mislukt.") from exc
