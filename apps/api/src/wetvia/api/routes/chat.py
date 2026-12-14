"""SSE chat route. The answer pipeline and configured mode come from app state."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Sequence
from contextlib import suppress
from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from nl_wetten_ingest import VoorstellenPagina
from wetvia.answer import (
    DocumentReview,
    FollowUpStep,
    Guidance,
    IncludedAnswerSource,
    MunicipalReply,
    VerifiedAnswer,
    guidance,
    municipal_answer,
)
from wetvia.api.deps import ChatContext, get_chat_context
from wetvia.api.routes.research import load_bills
from wetvia.api.routes.search import document_result, local_result, service_result
from wetvia.api.schemas.chat import (
    ChatAnswerEvent,
    ChatDoneEvent,
    ChatErrorEvent,
    ChatEvent,
    ChatMode,
    ChatRequest,
    ChatSourceCard,
    ChatSourcesEvent,
)
from wetvia.api.schemas.search import SourceMetadataResponse
from wetvia.llm import ChatMessage
from wetvia.retrieval import LocalResult, ServiceResult

_SAFE_ERROR_MESSAGE = "Er is een fout opgetreden bij het opstellen van het antwoord."
_NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no",
}

router = APIRouter(prefix="/api", tags=["chat"])


@router.post(
    "/chat",
    response_model=None,
    response_class=StreamingResponse,
    responses={
        status.HTTP_200_OK: {
            "description": "Server-sent events: sources, answer, optional error, then done.",
            "content": {
                "text/event-stream": {
                    "schema": {"type": "string"},
                    "x-event-schema": {"$ref": "#/components/schemas/ChatEvent"},
                }
            },
        }
    },
)
async def chat(
    request: ChatRequest,
    context: Annotated[ChatContext, Depends(get_chat_context)],
) -> StreamingResponse:
    """Select one configured pipeline for this request without provider fallback."""
    mode: ChatMode = request.mode or "local"
    peildatum = request.peildatum or datetime.now(ZoneInfo("Europe/Amsterdam")).date()
    if request.loketten is not None:
        services = await service_result(context.service_archive, request.loketten)
        return _private_stream(_service_events(services))
    if request.stappenplan is not None:
        try:
            guide = guidance(request.stappenplan)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return _private_stream(_guide_events(guide, peildatum))
    if request.documenten is not None:
        review = await document_result(context.retriever, request.documenten)
        return _private_stream(_document_events(review))
    if request.lokale_regels is not None:
        local = await local_result(context.local_archive, request.lokale_regels)
        return _private_stream(_local_events(local))
    if request.kamer_overzicht is not None:
        page = await load_bills(request.kamer_overzicht, context.kamer)
        return _private_stream(_bill_events(page))
    current_message = request.messages[-1]
    history = (
        ()
        if mode == "cloud"
        else tuple(
            ChatMessage(role=message.role, content=message.content)
            for message in request.messages[:-1]
        )
    )

    municipal = await municipal_answer(
        current_message.content,
        peildatum,
        history,
        archive=context.local_archive,
        services=context.service_archive,
    )
    if municipal is not None:
        return _private_stream(_municipal_events(municipal))
    answer_pipeline = context.answer_pipelines.get(mode)
    if answer_pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Requested chat mode is not configured.",
        )

    async def event_stream() -> AsyncIterator[bytes]:
        queue: asyncio.Queue[tuple[ChatEvent, asyncio.Future[None] | None]] = asyncio.Queue(
            maxsize=2
        )

        async def emit_sources(sources: Sequence[IncludedAnswerSource]) -> None:
            cards = [
                ChatSourceCard(
                    label=included.label,
                    chunk_id=included.source.chunk_id,
                    tekst=included.prompt_text,
                    metadata=SourceMetadataResponse.model_validate(
                        included.source.metadata,
                        from_attributes=True,
                    ),
                    score=included.score,
                )
                for included in sources
            ]
            acknowledged = asyncio.get_running_loop().create_future()
            await queue.put((ChatSourcesEvent(type="sources", sources=cards), acknowledged))
            await acknowledged

        async def generate_answer() -> None:
            try:
                result = await answer_pipeline.answer(
                    current_message.content,
                    peildatum,
                    history=history,
                    on_sources=emit_sources,
                )
                await queue.put((ChatAnswerEvent(type="answer", answer=result), None))
            except asyncio.CancelledError:
                raise
            except Exception:
                await queue.put((ChatErrorEvent(type="error", message=_SAFE_ERROR_MESSAGE), None))
            await queue.put((ChatDoneEvent(type="done"), None))

        task = asyncio.create_task(generate_answer())
        try:
            while True:
                event, acknowledged = await queue.get()
                yield _encode_event(event)
                if acknowledged is not None and not acknowledged.done():
                    acknowledged.set_result(None)
                if isinstance(event, ChatDoneEvent):
                    break
        finally:
            if not task.done():
                task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers=_NO_CACHE_HEADERS,
    )


def _private_stream(events: AsyncIterator[bytes]) -> StreamingResponse:
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        headers={**_NO_CACHE_HEADERS, "Cache-Control": "no-store"},
    )


async def _guide_events(guide: Guidance, as_of: date) -> AsyncIterator[bytes]:
    upcoming = next((s for s in guide.stappen if s.id == guide.volgende_stap), None)
    links = []
    if guide.loket:
        links.append(
            FollowUpStep.model_validate({"tekst": "Open het Omgevingsloket", "url": guide.loket})
        )
    if upcoming:
        links.append(FollowUpStep.model_validate({"tekst": upcoming.actie, "url": upcoming.bron}))
    answer = VerifiedAnswer(
        status="onzeker",
        peildatum=as_of,
        samenvatting=upcoming.actie
        if upcoming
        else "Je hebt de stappen doorgelopen. Controleer de uitkomst bij de bevoegde instantie.",
        punten=[],
        voorbehouden=[
            guide.aandachtspunt,
            f"Instructies nagezien op {guide.gecontroleerd_op}. Controleer of ze nog gelden.",
        ],
        vervolgstappen=links,
    )
    yield _encode_event(ChatSourcesEvent(type="sources", sources=[]))
    yield _encode_event(ChatAnswerEvent(type="answer", answer=answer, stappenplan=guide))
    yield _encode_event(ChatDoneEvent(type="done"))


async def _document_events(review: DocumentReview) -> AsyncIterator[bytes]:
    selection = review.selectie
    remaining = [item for item in review.punten if not item.bekeken]
    links = []
    if remaining:
        item = remaining[0]
        source = next(doc for doc in selection.bronnen if doc.chunk_id == item.bron_id)
        links.append(
            FollowUpStep.model_validate(
                {
                    "tekst": f"Lees artikel {item.artikel} van de Omgevingsregeling.",
                    "url": source.metadata.bron_url,
                }
            )
        )
        summary = f"Nog {len(remaining)} punten te bekijken. " + item.actie
    elif selection.ontbrekende_artikelen:
        summary = (
            "Er ontbreken artikelen op deze peildatum. Controleer de eisen in het Omgevingsloket."
        )
    else:
        summary = "Vergelijk je bijlagen nu met de lijst in het Omgevingsloket."
    answer = VerifiedAnswer(
        status="onzeker",
        peildatum=selection.peildatum,
        samenvatting=summary
        if len(summary.split()) <= 80
        else "Lees het volgende controlepunt in de Omgevingsregeling.",
        punten=[],
        voorbehouden=[review.toelichting, *selection.meldingen],
        vervolgstappen=links,
    )
    yield _encode_event(ChatSourcesEvent(type="sources", sources=[]))
    yield _encode_event(ChatAnswerEvent(type="answer", answer=answer, documenten=review))
    yield _encode_event(ChatDoneEvent(type="done"))


async def _municipal_events(reply: MunicipalReply) -> AsyncIterator[bytes]:
    yield _encode_event(ChatSourcesEvent(type="sources", sources=[]))
    yield _encode_event(
        ChatAnswerEvent(
            type="answer", answer=reply.answer, lokale_regels=reply.regels, loketten=reply.loketten
        )
    )
    yield _encode_event(ChatDoneEvent(type="done"))


async def _service_events(result: ServiceResult) -> AsyncIterator[bytes]:
    where = f" voor {result.gemeente}" if result.gemeente else " bij andere overheden"
    answer = VerifiedAnswer(
        status="onzeker",
        peildatum=result.peildatum,
        samenvatting=(
            f"Ik vond {result.totaal} loketpagina's{where}. "
            "Open de pagina van de juiste organisatie om de gevraagde stukken te controleren."
            if result.loketten
            else f"Ik vond geen passende loketpagina{where}. Controleer je zoekterm."
        ),
        punten=[],
        voorbehouden=result.meldingen,
        vervolgstappen=[
            FollowUpStep.model_validate(
                {
                    "tekst": f"{p.titel} · {p.soort} {p.organisatie}",
                    "url": p.url,
                }
            )
            for p in result.loketten
        ],
    )
    yield _encode_event(ChatSourcesEvent(type="sources", sources=[]))
    yield _encode_event(ChatAnswerEvent(type="answer", answer=answer, loketten=result))
    yield _encode_event(ChatDoneEvent(type="done"))


async def _local_events(result: LocalResult) -> AsyncIterator[bytes]:
    """Server-built links keep local records separate from BWB prompt sources."""
    answer = VerifiedAnswer(
        status="onzeker",
        peildatum=result.peildatum,
        samenvatting=(
            f"Voor {result.gemeente} vond ik {result.totaal} lokale teksttreffers. "
            f"Hieronder staan er {len(result.treffers)}. "
            "Lees de bepalingen en uitzonderingen in de officiële regeling."
        ),
        punten=[],
        voorbehouden=result.meldingen,
        vervolgstappen=[
            FollowUpStep.model_validate(
                {
                    "tekst": f"{hit.kop} · {hit.bron.titel} ({hit.bron.identifier})",
                    "url": hit.bron.url,
                }
            )
            for hit in result.treffers
        ],
    )
    yield _encode_event(ChatSourcesEvent(type="sources", sources=[]))
    yield _encode_event(ChatAnswerEvent(type="answer", answer=answer, lokale_regels=result))
    yield _encode_event(ChatDoneEvent(type="done"))


async def _bill_events(page: VoorstellenPagina) -> AsyncIterator[bytes]:
    """Server-rendered register entries. Keep them separate from cited law."""
    notes = [
        "De ontvangstdatum zegt niets over aanneming of inwerkingtreding. "
        "Dit overzicht is niet gefilterd op de tekst van je vraag.",
        f"Geraadpleegd op {page.opgehaald_op.isoformat()}.",
    ]
    if page.alleen_initiatief:
        notes.append("Alleen als initiatiefvoorstel geregistreerde documenten zijn geselecteerd.")
    if page.volgende_offset is not None:
        notes.append(f"Er zijn meer registraties. Gebruik offset {page.volgende_offset}.")
    if page.overgeslagen:
        notes.append(f"{page.overgeslagen} registraties konden niet worden bevestigd.")
    answer = VerifiedAnswer(
        status="onzeker",
        peildatum=page.tot_en_met,
        punten=[],
        voorbehouden=notes,
        samenvatting=(
            f"De Tweede Kamer registreerde in de periode {page.vanaf} tot en met "
            f"{page.tot_en_met} de volgende ontvangen voorstellen. "
            f"Deze pagina toont {len(page.voorstellen)} resultaten."
        )
        if page.voorstellen
        else (
            "Op deze pagina zijn geen voorstellen bevestigd. Hieruit volgt niet dat er "
            "geen voorstellen zijn ontvangen."
        ),
        vervolgstappen=[
            FollowUpStep.model_validate(
                {
                    "tekst": f"{item.ontvangen} · {item.documentnummer} · {item.titel}",
                    "url": item.document,
                }
            )
            for item in page.voorstellen
        ],
    )
    yield _encode_event(ChatSourcesEvent(type="sources", sources=[]))
    yield _encode_event(ChatAnswerEvent(type="answer", answer=answer))
    yield _encode_event(ChatDoneEvent(type="done"))


def _encode_event(event: ChatEvent) -> bytes:
    data = json.dumps(event.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":"))
    return f"event: {event.type}\ndata: {data}\n\n".encode()


__all__ = ["router"]
