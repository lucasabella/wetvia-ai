"""Small synthetic KOOP envelopes. No live network or invented statutory text."""

import asyncio
from datetime import date

import httpx
import pytest

from nl_wetten_ingest import KamerClient, Publication, PublicationError

DAY = date(2026, 1, 1)


def record(n, *, chamber="Tweede", published="2025-01-01"):
    kind = "Voorstel van wet" if n == 2 else "Memorie van toelichting"
    return f"""<originalData><identifier>kst-36571-{n}</identifier>
        <creator>{chamber} Kamer der Staten-Generaal</creator>
        <available>{published}</available><dossiertitel>Test</dossiertitel>
        <dossiernummer>36571</dossiernummer><documenttitel>{kind}</documenttitel>
        <url>https://untrusted.invalid</url></originalData>"""


def document(n):
    return f"""<officiele-publicatie><kamerstuk><kamerstukkop>
        <tekstregel inhoud="kamernummer">2</tekstregel></kamerstukkop>
        <dossier><dossiernummer><dossiernr>36 571</dossiernr></dossiernummer></dossier>
        <stuk><stuknr><ondernummer>{n}</ondernummer></stuknr>
        <algemeen><al>Test <em>met opmaak</em></al></algemeen></stuk>
        </kamerstuk></officiele-publicatie>"""


def test_search_filters_dates_and_chamber_and_downloads_only_official_documents():
    urls = []

    def handler(req):
        urls.append(req.url)
        if req.url.host == "repository.overheid.nl":
            return httpx.Response(
                200,
                text=f"""<root><numberOfRecords>4</numberOfRecords>
                {record(2)}{record(3)}{record(4, chamber="Eerste")}
                {record(5, published="2027-01-01")}</root>""",
            )
        assert req.url.host == "zoek.officielebekendmakingen.nl"
        return httpx.Response(200, text=document(2 if req.url.path.endswith("-2.xml") else 3))

    client = KamerClient(transport=httpx.MockTransport(handler))
    hits = asyncio.run(client.find("36 571", DAY, bills_only=True))
    assert [r.identifier for r in hits] == ["kst-36571-2"]
    assert "kst/36571" in urls[0].params["query"]
    hits = asyncio.run(client.find("Test", DAY, bills_only=False))
    assert len(hits) == 2 and "Test" in urls[1].params["query"]
    papers = asyncio.run(client.papers(hits[0].identifier, DAY))
    assert [p.publication.kind for p in papers] == ["Voorstel van wet", "Memorie van toelichting"]
    assert papers[0].body == "Test met opmaak"
    assert len(urls) == 5


@pytest.mark.parametrize("xml", [document(3), "<broken", "<!DOCTYPE test><root/>"])
def test_mismatched_or_invalid_primary_text_fails_closed(xml):
    def handler(req):
        if req.url.path == "/sru":
            return httpx.Response(
                200, text=f"<r><numberOfRecords>1</numberOfRecords>{record(2)}</r>"
            )
        return httpx.Response(200, text=xml)

    client = KamerClient(transport=httpx.MockTransport(handler))
    with pytest.raises(PublicationError):
        asyncio.run(client.papers("kst-36571-2", DAY))


def test_no_arbitrary_urls_or_query_operators():
    client = KamerClient(transport=httpx.MockTransport(lambda req: pytest.fail(str(req.url))))
    with pytest.raises(ValueError):
        asyncio.run(client.papers("https://example.test", DAY))
    with pytest.raises(ValueError):
        asyncio.run(client.find('test" OR dt.type=="x', DAY, bills_only=False))


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("Voorstel van wet (herdruk)", True),
        ("Gewijzigd voorstel van wet", True),
        ("Brief inzake het initiatiefvoorstel van wet", False),
        ("Amendement op het voorstel van wet", False),
    ],
)
def test_bill_classification_uses_document_type(kind, expected):
    assert Publication("kst-36571-2", "Test", kind, DAY).is_bill is expected
