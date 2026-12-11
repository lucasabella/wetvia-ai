"""Tests voor de TK-client. Geen netwerk: alles via ``httpx.MockTransport``."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import httpx
import pytest

from kamerchat.tk import client as client_module
from kamerchat.tk.client import TkApiError, TkClient
from kamerchat.tk.models import PUBLICATIE_RANG, VerslagMeta, kies_publicatie

BASE_URL = "https://tk.test/OData/v4/2.0"
VERSLAG_ID = UUID("3be5aa0a-76e4-4aa2-ad31-06a6e54efa79")
VERGADERING_ID = UUID("7bb89bb7-39c9-496a-b411-c0b0b12d1a7b")


def record(verslag_id: UUID = VERSLAG_ID, **overschrijven: Any) -> dict[str, Any]:
    """Eén ``Verslag``-record zoals de API het teruggeeft."""
    basis: dict[str, Any] = {
        "Id": str(verslag_id),
        "Soort": "Eindpublicatie",
        "Status": "Gecorrigeerd",
        "ContentType": "text/xml",
        "ContentLength": 942406,
        "ApiGewijzigdOp": "2024-08-22T13:54:41.495749Z",
        "Vergadering_Id": str(VERGADERING_ID),
        "Vergadering": {
            "Datum": "2024-06-12T00:00:00+02:00",
            "Soort": "Plenair",
            "Titel": "83e vergadering, woensdag 12 juni 2024",
            "Vergaderjaar": "2023-2024",
        },
    }
    basis.update(overschrijven)
    return basis


def pagina(*records: dict[str, Any]) -> httpx.Response:
    """Een OData-respons met een ``value``-lijst."""
    return httpx.Response(200, json={"value": list(records)})


def nep_slaap(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Vervang de wachttijd tussen pogingen en houd de wachttijden bij."""
    wachttijden: list[float] = []

    async def slaap(seconden: float) -> None:
        wachttijden.append(seconden)

    monkeypatch.setattr(client_module, "_sleep", slaap)
    return wachttijden


async def test_list_verslagen_stuurt_de_verwachte_query() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        return pagina(record())

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        metas = await tk.list_verslagen()

    assert len(metas) == 1
    request = verzoeken[0]
    assert request.url.path == "/OData/v4/2.0/Verslag"
    parameters = request.url.params
    assert parameters["$top"] == "250"
    assert parameters["$skip"] == "0"
    assert (
        parameters["$select"]
        == "Id,Soort,Status,ContentType,ContentLength,Vergadering_Id,ApiGewijzigdOp"
    )
    assert parameters["$expand"] == "Vergadering($select=Datum,Soort,Titel,Vergaderjaar)"
    assert parameters["$filter"] == "Verwijderd eq false"
    assert parameters["$orderby"] == "ApiGewijzigdOp asc"
    # De dollar en de waarden met spaties en quotes gaan percent-encoded over de lijn.
    # httpx encodeert een spatie in de query als '+'; de echte API accepteert dat (getest).
    ruw = str(request.url)
    assert "%24filter" in ruw
    assert "Verwijderd+eq+false" in ruw
    assert "$filter" not in ruw
    assert " " not in ruw


async def test_list_verslagen_mapt_velden_en_uitgeklapte_vergadering() -> None:
    async with TkClient(BASE_URL, transport=httpx.MockTransport(lambda _: pagina(record()))) as tk:
        (meta,) = await tk.list_verslagen()

    assert meta.id == VERSLAG_ID
    assert meta.vergadering_id == VERGADERING_ID
    assert meta.publicatiestatus == "Gecorrigeerd"
    assert meta.publicatie_soort == "Eindpublicatie"
    assert meta.content_type == "text/xml"
    assert meta.content_length == 942406
    assert meta.api_gewijzigd_op == datetime(2024, 8, 22, 13, 54, 41, 495749, tzinfo=UTC)
    assert meta.datum == date(2024, 6, 12)
    assert meta.vergadering_soort == "Plenair"
    assert meta.titel == "83e vergadering, woensdag 12 juni 2024"
    assert meta.vergaderjaar == "2023-2024"


async def test_list_verslagen_zonder_uitgeklapte_vergadering() -> None:
    kaal = record(Vergadering=None)

    async with TkClient(BASE_URL, transport=httpx.MockTransport(lambda _: pagina(kaal))) as tk:
        (meta,) = await tk.list_verslagen()

    assert meta.datum is None
    assert meta.titel is None
    assert meta.vergadering_soort is None
    assert meta.vergaderjaar is None


async def test_filter_met_gewijzigd_sinds_en_vergaderjaar() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        return pagina()

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        await tk.list_verslagen(
            skip=250,
            gewijzigd_sinds=datetime(2026, 11, 1, tzinfo=UTC),
            vergaderjaar="2025-2026",
        )
        await tk.list_verslagen(gewijzigd_sinds=datetime(2026, 11, 1, 2, 0))

    eerste, tweede = verzoeken
    assert eerste.url.params["$skip"] == "250"
    assert eerste.url.params["$filter"] == (
        "Verwijderd eq false and ApiGewijzigdOp gt 2026-11-01T00:00:00Z "
        "and Vergadering/Vergaderjaar eq '2025-2026'"
    )
    # Een datetime zonder tijdzone telt als UTC.
    assert tweede.url.params["$filter"] == (
        "Verwijderd eq false and ApiGewijzigdOp gt 2026-11-01T02:00:00Z"
    )


async def test_iter_verslagen_pagineert_tot_een_pagina_leeg_is() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        skip = int(request.url.params["$skip"])
        if skip == 0:
            return pagina(record(UUID(int=1)), record(UUID(int=2)))
        if skip == 2:
            return pagina(record(UUID(int=3)))
        return pagina()

    async with TkClient(BASE_URL, page_size=2, transport=httpx.MockTransport(handler)) as tk:
        metas = [meta async for meta in tk.iter_verslagen()]

    assert [meta.id for meta in metas] == [UUID(int=1), UUID(int=2), UUID(int=3)]
    assert [request.url.params["$skip"] for request in verzoeken] == ["0", "2", "3"]
    assert {request.url.params["$top"] for request in verzoeken} == {"2"}


async def test_iter_verslagen_stopt_na_max_items() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        return pagina(record(UUID(int=1)), record(UUID(int=2)), record(UUID(int=3)))

    async with TkClient(BASE_URL, page_size=3, transport=httpx.MockTransport(handler)) as tk:
        eerste = [meta async for meta in tk.iter_verslagen(max_items=2)]
        geen = [meta async for meta in tk.iter_verslagen(max_items=0)]

    assert [meta.id for meta in eerste] == [UUID(int=1), UUID(int=2)]
    assert geen == []
    # max_items=2 past binnen de eerste pagina; max_items=0 doet geen request.
    assert len(verzoeken) == 1


async def test_iter_verslagen_stopt_na_max_items_over_meerdere_paginas() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        skip = int(request.url.params["$skip"])
        if skip == 0:
            return pagina(record(UUID(int=1)), record(UUID(int=2)))
        return pagina(record(UUID(int=3)), record(UUID(int=4)))

    async with TkClient(BASE_URL, page_size=2, transport=httpx.MockTransport(handler)) as tk:
        metas = [meta async for meta in tk.iter_verslagen(max_items=3)]

    assert [meta.id for meta in metas] == [UUID(int=1), UUID(int=2), UUID(int=3)]
    assert [request.url.params["$skip"] for request in verzoeken] == ["0", "2"]


async def test_iter_verslagen_schuift_op_met_de_echte_paginagrootte() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        skip = int(request.url.params["$skip"])
        if skip < 2:
            # De API mag minder terugsturen dan opgevraagd; we mogen dan niet verspringen.
            return pagina(record(UUID(int=skip + 1)))
        return pagina()

    async with TkClient(BASE_URL, page_size=250, transport=httpx.MockTransport(handler)) as tk:
        metas = [meta async for meta in tk.iter_verslagen()]

    assert [meta.id for meta in metas] == [UUID(int=1), UUID(int=2)]
    assert [request.url.params["$skip"] for request in verzoeken] == ["0", "1", "2"]


async def test_retry_op_5xx_met_exponentiele_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    wachttijden = nep_slaap(monkeypatch)
    pogingen = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal pogingen
        pogingen += 1
        if pogingen < 3:
            return httpx.Response(503, text="te druk, probeer later")
        return pagina(record())

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        metas = await tk.list_verslagen()

    assert len(metas) == 1
    assert pogingen == 3
    assert wachttijden == [0.5, 1.0]


async def test_retry_op_transportfout(monkeypatch: pytest.MonkeyPatch) -> None:
    wachttijden = nep_slaap(monkeypatch)
    pogingen = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal pogingen
        pogingen += 1
        if pogingen == 1:
            raise httpx.ConnectError("verbinding geweigerd", request=request)
        return pagina(record())

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        metas = await tk.list_verslagen()

    assert len(metas) == 1
    assert pogingen == 2
    assert wachttijden == [0.5]


async def test_retry_exhaustie_geeft_runtimeerror(monkeypatch: pytest.MonkeyPatch) -> None:
    nep_slaap(monkeypatch)
    pogingen = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal pogingen
        pogingen += 1
        return httpx.Response(500, text="kapot")

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        with pytest.raises(TkApiError) as fout:
            await tk.list_verslagen()

    assert isinstance(fout.value, RuntimeError)
    assert "HTTP 500" in str(fout.value)
    assert "kapot" in str(fout.value)
    assert "3 pogingen" in str(fout.value)
    assert pogingen == 3


async def test_clientfout_wordt_niet_herhaald(monkeypatch: pytest.MonkeyPatch) -> None:
    wachttijden = nep_slaap(monkeypatch)
    pogingen = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal pogingen
        pogingen += 1
        return httpx.Response(400, text="Ongeldige query: onbekende eigenschap")

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        with pytest.raises(TkApiError) as fout:
            await tk.list_verslagen()

    assert "HTTP 400" in str(fout.value)
    assert "onbekende eigenschap" in str(fout.value)
    assert fout.value.status == 400
    assert pogingen == 1
    assert wachttijden == []


async def test_get_verslag_haalt_metadata_op() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        return httpx.Response(200, json=record())

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        meta = await tk.get_verslag(VERSLAG_ID)

    assert meta is not None
    assert meta.id == VERSLAG_ID
    assert meta.datum == date(2024, 6, 12)
    assert meta.vergaderjaar == "2023-2024"
    request = verzoeken[0]
    assert request.url.path == f"/OData/v4/2.0/Verslag({VERSLAG_ID})"
    assert request.url.params["$expand"] == "Vergadering($select=Datum,Soort,Titel,Vergaderjaar)"


async def test_get_verslag_geeft_none_bij_404() -> None:
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        # De echte API antwoordt met een lege body op een onbekend id.
        return httpx.Response(404)

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        meta = await tk.get_verslag(VERSLAG_ID)

    assert meta is None
    assert len(verzoeken) == 1


async def test_get_verslag_geeft_fout_bij_andere_status() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="Ongeldige sleutel")

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        with pytest.raises(TkApiError) as fout:
            await tk.get_verslag(VERSLAG_ID)

    assert fout.value.status == 400
    assert "Ongeldige sleutel" in str(fout.value)


async def test_download_verslag_geeft_ruwe_xml_bytes() -> None:
    xml = b'\xef\xbb\xbf<?xml version="1.0" encoding="UTF-8"?><vlosCoreDocument/>'
    verzoeken: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        verzoeken.append(request)
        return httpx.Response(200, content=xml, headers={"Content-Type": "text/xml; charset=utf-8"})

    async with TkClient(BASE_URL, transport=httpx.MockTransport(handler)) as tk:
        data = await tk.download_verslag(VERSLAG_ID)
        bron_url = tk.resource_url(VERSLAG_ID)

    assert data == xml
    assert verzoeken[0].url.path == f"/OData/v4/2.0/Verslag({VERSLAG_ID})/resource"
    assert bron_url == f"{BASE_URL}/Verslag({VERSLAG_ID})/resource"


def test_page_size_boven_het_maximum_wordt_geweigerd() -> None:
    with pytest.raises(ValueError, match="page_size"):
        TkClient(BASE_URL, page_size=251)
    with pytest.raises(ValueError, match="page_size"):
        TkClient(BASE_URL, page_size=0)


async def test_client_buiten_contextmanager_faalt_duidelijk() -> None:
    tk = TkClient(BASE_URL)
    with pytest.raises(RuntimeError, match="niet gestart"):
        await tk.list_verslagen()


async def test_contextmanager_sluit_de_http_client() -> None:
    tk = TkClient(BASE_URL, transport=httpx.MockTransport(lambda _: pagina(record())))
    async with tk:
        assert await tk.list_verslagen()
    with pytest.raises(RuntimeError, match="niet gestart"):
        await tk.list_verslagen()


# --- domeinlogica van ``kamerchat.tk.models`` ---------------------------------


def meta(
    status: str,
    nummer: int,
    *,
    gewijzigd: datetime = datetime(2024, 8, 22, tzinfo=UTC),
) -> VerslagMeta:
    """Eén ``VerslagMeta`` voor de dedupe-tests."""
    return VerslagMeta(
        id=UUID(int=nummer),
        vergadering_id=VERGADERING_ID,
        publicatiestatus=status,
        publicatie_soort="Eindpublicatie",
        content_type="text/xml",
        content_length=1000,
        api_gewijzigd_op=gewijzigd,
        datum=date(2024, 6, 12),
        vergadering_soort="Plenair",
        titel="83e vergadering, woensdag 12 juni 2024",
        vergaderjaar="2023-2024",
    )


def test_publicatie_rang_ordent_de_publicatiestadia() -> None:
    assert PUBLICATIE_RANG == {"Gecorrigeerd": 3, "Casco": 2, "Ongecorrigeerd": 1}


def test_kies_publicatie_kiest_het_gecorrigeerde_verslag() -> None:
    ongecorrigeerd = meta("Ongecorrigeerd", 1, gewijzigd=datetime(2024, 9, 1, tzinfo=UTC))
    casco = meta("Casco", 2, gewijzigd=datetime(2024, 8, 1, tzinfo=UTC))
    gecorrigeerd = meta("Gecorrigeerd", 3, gewijzigd=datetime(2024, 7, 1, tzinfo=UTC))

    gekozen = kies_publicatie([ongecorrigeerd, casco, gecorrigeerd])

    assert gekozen is gecorrigeerd


def test_kies_publicatie_breekt_gelijkspel_met_de_laatste_wijziging() -> None:
    oud = meta("Gecorrigeerd", 1, gewijzigd=datetime(2024, 1, 1, tzinfo=UTC))
    nieuw = meta("Gecorrigeerd", 2, gewijzigd=datetime(2024, 2, 1, tzinfo=UTC))

    assert kies_publicatie([oud, nieuw]) is nieuw
    assert kies_publicatie([nieuw, oud]) is nieuw


def test_kies_publicatie_negeert_onbekende_status() -> None:
    vreemd = meta("Concept", 1, gewijzigd=datetime(2025, 1, 1, tzinfo=UTC))
    casco = meta("Casco", 2, gewijzigd=datetime(2024, 1, 1, tzinfo=UTC))

    assert kies_publicatie([vreemd, casco]) is casco


def test_kies_publicatie_op_een_lege_reeks_geeft_none() -> None:
    assert kies_publicatie([]) is None
