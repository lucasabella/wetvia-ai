"""Offline registration contract and page boundaries."""

import asyncio
from datetime import date

import httpx
import pytest

from nl_wetten_ingest import KamerClient, PublicationError, voorstellen

DAY = date(2026, 3, 29)
ROW = {
    "DocumentNummer": "2026D00001",
    "Titel": "Test",
    "Kamer": 2,
    "Verwijderd": False,
    "Id": "00000000-0000-0000-0000-000000000001",
    "Soort": "Voorstel van wet (initiatiefvoorstel)",
    "DatumOntvangst": "2026-03-28T23:00:00Z",
    "Kamerstukdossier": [{"Nummer": 12345, "Kamer": "Tweede Kamer", "Verwijderd": False}],
    "Volgnummer": 2,
}


def test_amsterdam_calendar_page_and_origin():
    def handle(request):
        assert request.url.host == "gegevensmagazijn.tweedekamer.nl"
        params = request.url.params
        assert "2026-03-28T23:00:00Z" in params["$filter"]
        assert "2026-03-29T22:00:00Z" in params["$filter"]
        assert params["$top"] == "3" and params["$skip"] == "4"
        return httpx.Response(
            200, json={"value": [ROW, ROW, ROW], "@odata.nextLink": "https://invalid.test"}
        )

    result = asyncio.run(
        voorstellen(KamerClient(transport=httpx.MockTransport(handle)), DAY, DAY, limit=2, offset=4)
    )
    assert result.volgende_offset == 6 and result.overgeslagen == 1
    (item,) = result.voorstellen
    assert item.ontvangen == DAY and item.kamerstuk == "kst-12345-2"
    assert item.document == item.registratie + "/resource"


@pytest.mark.parametrize(
    "change",
    [
        {"Id": "https://invalid.test"},
        {"Kamer": 1},
        {"Verwijderd": True},
        {"Soort": "Amendement"},
        {"DatumOntvangst": "2026-03-29T22:00:00Z"},
        {"DatumOntvangst": "2026-03-29"},
        {"Titel": None},
        {"DocumentNummer": "invalid"},
    ],
)
def test_exclude_non_matching_records(change):
    rows = [ROW | change, ROW | {"Kamerstukdossier": []}]
    client = KamerClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"value": rows}))
    )
    result = asyncio.run(voorstellen(client, DAY, DAY))
    assert result.overgeslagen == 1 and result.voorstellen[0].kamerstuk is None
    assert result.volgende_offset is None


@pytest.mark.parametrize("body", [b"invalid", b'{"error":{}}', b'{"value":null}'])
def test_failure_is_not_an_empty_page(body):
    client = KamerClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body)))
    with pytest.raises(PublicationError):
        asyncio.run(voorstellen(client, DAY, DAY))


def test_initiative_filter_rechecked_and_dossier_suffix_preserved():
    def handle(request):
        assert "Soort eq 'Voorstel van wet'" not in request.url.params["$filter"]
        dossier = ROW["Kamerstukdossier"][0] | {"Toevoeging": "(R1234)"}
        return httpx.Response(
            200,
            json={
                "value": [
                    ROW | {"Soort": "Voorstel van wet", "DocumentNummer": "2026D00003"},
                    ROW | {"Kamerstukdossier": [dossier]},
                ]
            },
        )

    page = asyncio.run(
        voorstellen(
            KamerClient(transport=httpx.MockTransport(handle)), DAY, DAY, initiatives_only=True
        )
    )
    assert page.alleen_initiatief and page.overgeslagen == 1
    (item,) = page.voorstellen
    assert item.dossiernummer == "12345 (R1234)" and item.kamerstuk is None
