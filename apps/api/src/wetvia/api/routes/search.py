"""Date-aware legal search and source lookup endpoints."""

import asyncio
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from wetvia.answer import (
    Activity,
    DocumentRequest,
    DocumentReview,
    Requirements,
    requirements,
    review_documents,
)
from wetvia.api.deps import get_retriever
from wetvia.api.schemas.chat import LocalRequest, ServiceRequest
from wetvia.api.schemas.search import (
    ScoredChunkResponse,
    SearchResponse,
    SourceDocumentResponse,
    SourceMetadataResponse,
)
from wetvia.retrieval import (
    LocalArchive,
    LocalArchiveError,
    LocalDateMismatch,
    LocalDirectory,
    LocalResult,
    RegulationCoverage,
    Retriever,
    ScoredChunk,
    SearchMode,
    ServiceArchive,
    ServiceDirectory,
    ServiceResult,
    SourceDocument,
    UnknownLocalSource,
    UnknownMunicipality,
    lexical_query,
)

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search", response_model=SearchResponse)
async def search_chunks(
    request: Request,
    q: Annotated[str, Query(min_length=1, max_length=2000)],
    peildatum: date,
    retriever: Annotated[Retriever, Depends(get_retriever)],
    k: Annotated[int, Query(ge=1, le=60)] = 8,
    include_future: bool = False,
    mode: SearchMode = "hybrid",
) -> SearchResponse:
    if not q.strip():
        raise HTTPException(status_code=422, detail="q must not be blank")
    if request.app.state.keyword_only:
        if "mode" in request.query_params and mode != "fts":
            raise HTTPException(503, "Only keyword search is enabled in lightweight mode.")
        mode = "fts"
    try:
        results = await retriever.search(
            lexical_query(q) if mode == "fts" else q,
            peildatum,
            k,
            include_future=include_future,
            mode=mode,
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Search is unavailable because the embedding space is misconfigured.",
        ) from exc
    return SearchResponse(results=[_scored_response(result) for result in results])


@router.get("/sources/{chunk_id}", response_model=SourceDocumentResponse)
async def read_source(
    chunk_id: UUID,
    retriever: Annotated[Retriever, Depends(get_retriever)],
    peildatum: date | None = None,
) -> SourceDocumentResponse:
    source = await retriever.get_source(chunk_id, peildatum=peildatum)
    if source is None:
        raise HTTPException(status_code=404, detail="Source chunk not found.")
    return _source_response(source)


def _scored_response(result: ScoredChunk) -> ScoredChunkResponse:
    return ScoredChunkResponse(source=_source_response(result.source), score=result.score)


def _source_response(source: SourceDocument) -> SourceDocumentResponse:
    return SourceDocumentResponse(
        chunk_id=source.chunk_id,
        tekst=source.tekst,
        metadata=SourceMetadataResponse.model_validate(source.metadata, from_attributes=True),
    )


@router.get("/vergunning/vereisten")
async def permit_requirements(
    activiteit: Activity,
    peildatum: date,
    retriever: Annotated[Retriever, Depends(get_retriever)],
) -> Requirements:
    """Lees de toepasselijke selectie voor een in het Omgevingsloket gekozen activiteit."""
    return await requirements(retriever, activiteit, peildatum)


@router.post("/vergunning/documenten")
async def document_review(
    body: DocumentRequest,
    response: Response,
    retriever: Annotated[Retriever, Depends(get_retriever)],
) -> DocumentReview:
    """Loop stukken door zonder persoonsgegevens, uploads of een beoordeling van volledigheid."""
    response.headers["Cache-Control"] = "no-store"
    return await document_result(retriever, body)


async def document_result(reader: Retriever | None, body: DocumentRequest) -> DocumentReview:
    if reader is None:
        raise HTTPException(503, "Landelijke regelgeving is niet ingesteld.")
    try:
        return await review_documents(reader, body)
    except ValueError as exc:
        raise HTTPException(422, "De bekeken punten passen niet bij deze selectie.") from exc


@router.get("/corpus")
async def corpus(
    peildatum: date,
    retriever: Annotated[Retriever, Depends(get_retriever)],
) -> list[RegulationCoverage]:
    """Lokale beschikbaarheid per regeling. Bronwijziging is geen laatste synchronisatietijd."""
    return await retriever.coverage(peildatum)


def _configured(archive: LocalArchive | None) -> LocalArchive:
    if archive is None:
        raise HTTPException(503, "Er is geen gemeentelijke index ingesteld.")
    return archive


@router.get("/vergunning/gemeenten")
async def directory(request: Request) -> LocalDirectory:
    """Gemeentecodes, officiële versies en aantal artikelen per lokale regeling."""
    try:
        return await asyncio.to_thread(_configured(request.app.state.local_archive).directory)
    except LocalArchiveError as exc:
        raise HTTPException(503, "Gemeentelijke index niet beschikbaar.") from exc


async def local_result(archive: LocalArchive | None, body: LocalRequest) -> LocalResult:
    try:
        return await asyncio.to_thread(
            _configured(archive).search,
            body.gemeente,
            body.zoekterm,
            body.peildatum,
            body.aantal,
            identifier=body.regeling,
        )
    except (UnknownLocalSource, UnknownMunicipality) as exc:
        raise HTTPException(404, str(exc)) from exc
    except LocalDateMismatch as exc:
        raise HTTPException(409, str(exc)) from exc
    except LocalArchiveError as exc:
        raise HTTPException(503, "Gemeentelijke index niet beschikbaar.") from exc


@router.post("/vergunning/lokaal")
async def local_rules(body: LocalRequest, request: Request, response: Response) -> LocalResult:
    """Zoek offline in één gemeente op de peildatum van de lokale index."""
    response.headers["Cache-Control"] = "no-store"
    return await local_result(request.app.state.local_archive, body)


@router.get("/loketten/organisaties")
async def services_directory(request: Request) -> ServiceDirectory:
    """Loketten per officiële organisatie in de ingestelde catalogus."""
    archive: ServiceArchive | None = request.app.state.service_archive
    if archive is None:
        raise HTTPException(503, "Geen lokettenindex ingesteld.")
    try:
        return await asyncio.to_thread(archive.directory)
    except LocalArchiveError as exc:
        raise HTTPException(503, "Lokettenindex niet beschikbaar.") from exc


async def service_result(archive: ServiceArchive | None, body: ServiceRequest) -> ServiceResult:
    if archive is None:
        raise HTTPException(503, "Geen lokettenindex ingesteld.")
    try:
        return await asyncio.to_thread(
            archive.search,
            body.zoekterm,
            body.peildatum,
            municipality=body.gemeente,
            authority=body.organisatie,
            audience=body.doelgroep,
            limit=body.aantal,
        )
    except UnknownMunicipality as exc:
        raise HTTPException(404, str(exc)) from exc
    except LocalDateMismatch as exc:
        raise HTTPException(409, str(exc)) from exc
    except LocalArchiveError as exc:
        raise HTTPException(503, "Lokettenindex niet beschikbaar.") from exc


@router.post("/loketten/zoeken")
async def search_services(
    body: ServiceRequest, request: Request, response: Response
) -> ServiceResult:
    """Zoek offline in Nederlandstalige productpagina's van overheidsorganisaties."""
    response.headers["Cache-Control"] = "no-store"
    return await service_result(request.app.state.service_archive, body)


__all__ = ["router"]
