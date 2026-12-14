"""Small synthetic KOOP envelopes. No live network or invented statutory text."""

import asyncio
from datetime import date
from uuid import UUID

import httpx
import pytest

from nl_wetten_ingest import KamerClient, Publication, PublicationError, dossier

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


def _case(n, outcome):
    agenda_id = str(UUID(int=20))
    return {
        "Id": str(UUID(int=n)),
        "Nummer": str(n),
        "Verwijderd": False,
        "Soort": "Wetgeving" if n == 2 else "Amendement",
        "Document": [
            {
                "Volgnummer": n,
                "Verwijderd": False,
                "Kamer": 2,
                "Kamerstukdossier": [{"Nummer": 36571, "Verwijderd": False}],
            }
        ],
        "Agendapunt": [
            {
                "Id": agenda_id,
                "Verwijderd": False,
                "Activiteit": {
                    "Id": str(UUID(int=21)),
                    "Soort": "Stemmingen",
                    "Datum": "2025-02-01T10:00:00+01:00",
                    "Status": "Uitgevoerd",
                    "Kamer": "Tweede Kamer",
                    "Besloten": False,
                    "Verwijderd": False,
                },
            }
        ],
        "Besluit": [
            {
                "Agendapunt_Id": agenda_id,
                "StemmingsSoort": "Hoofdelijk",
                "Status": "Besluit",
                "Id": str(UUID(int=n + 30)),
                "BesluitSoort": outcome,
                "Verwijderd": False,
            }
        ],
        "VervangenVanuit": [{"Nummer": "9"}] if n == 10 else [],
    }


def test_vote_follows_case_even_with_shared_agenda_and_replaced_amendment():
    def handler(req):
        if req.url.host == "repository.overheid.nl":
            papers = record(2) + record(3) + record(4, published="2027-01-01")
            for n in (9, 10):
                papers += record(n).replace("Memorie van toelichting", "Amendement")
            papers += (
                record(11)
                .replace("Memorie van toelichting", "Brief over nota van wijziging")
                .replace(
                    "</originalData>", "<subrubriek>Brief regering</subrubriek></originalData>"
                )
            )
            return httpx.Response(200, text=f"<r><numberOfRecords>6</numberOfRecords>{papers}</r>")
        if req.url.host == "zoek.officielebekendmakingen.nl":
            ref = '<extref doc="https://wetten.overheid.nl/BWBR0004627/2020-01-01">Test</extref>'
            return httpx.Response(
                200,
                text=document(2).replace(
                    "Test", ref * 2 + ref.replace("wetten.overheid.nl", "other.test")
                ),
            )
        assert req.url.host == "gegevensmagazijn.tweedekamer.nl"
        assert "k/Nummer eq 36571" in req.url.params["$filter"]
        first = _case(2, "Aangenomen")
        amendment = _case(10, "Verworpen")
        old = _case(9, "Oud")
        old["Besluit"] = []
        activity = first["Agendapunt"][0]["Activiteit"]
        for i, overrides in enumerate(
            [
                {},
                {"Besloten": True},
                {"Verwijderd": True},
                {"Datum": "2027-01-01"},
                {"Status": "Gepland"},
            ]
        ):
            first["Agendapunt"].append(
                {
                    "Id": str(UUID(int=100 + i)),
                    "Verwijderd": False,
                    "Activiteit": activity
                    | {"Id": str(UUID(int=200 + i)), "Soort": "Plenair debat", "Onderwerp": "Test"}
                    | overrides,
                }
            )
        wrong = _case(9, "Verkeerd dossier")
        wrong["Nummer"] = "ander"
        wrong["Document"][0]["Kamerstukdossier"][0]["Nummer"] = 55555
        return httpx.Response(200, json={"value": [first, amendment, old, wrong]})

    result = asyncio.run(
        dossier(KamerClient(transport=httpx.MockTransport(handler)), "kst-36571-10", DAY)
    )
    nodes = {n.id: n for n in result.knopen}
    assert not result.meldingen and result.basis == "kst-36571-2"
    assert len(nodes) == 8
    assert {
        e.van: nodes[e.naar].titel for e in result.relaties if e.verband == "uitslag Tweede Kamer"
    } == {"kst-36571-2": "Aangenomen", "kst-36571-10": "Verworpen"}
    assert [(e.van, e.naar) for e in result.relaties if e.verband == "vervangt"] == [
        ("kst-36571-10", "kst-36571-9")
    ]
    assert [n.id for n in nodes.values() if n.soort == "debat"] == [str(UUID(int=200))]
    assert [e.naar for e in result.relaties if e.verband == "verwijst naar"] == ["BWBR0004627"]


def test_partial_dossier_keeps_papers_and_reports_each_failure():
    def handler(req):
        if req.url.path == "/sru":
            return httpx.Response(
                200, text=f"<r><numberOfRecords>1</numberOfRecords>{record(2)}</r>"
            )
        return httpx.Response(503)

    client = KamerClient(transport=httpx.MockTransport(handler))
    result = asyncio.run(dossier(client, "kst-36571-2", DAY))
    assert len(result.knopen) == 1 and not result.relaties
    assert len(result.meldingen) == 2
    with pytest.raises(LookupError):
        asyncio.run(dossier(client, "kst-36571-2", date(2024, 1, 1)))
    with pytest.raises(ValueError):
        asyncio.run(dossier(client, "kst-36571-2?query", DAY))
