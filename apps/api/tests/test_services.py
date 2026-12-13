"""A catalog link is a navigation aid, never evidence of the law."""

import asyncio
import json
from dataclasses import replace
from datetime import date
from zipfile import ZipFile

import httpx
import pytest

from nl_wetten_ingest import CatalogError, CatalogPage, Product
from wetvia.api import create_app
from wetvia.api.deps import HealthContext
from wetvia.core import public_service_url
from wetvia.ingest import write_service_archive
from wetvia.retrieval import (
    LocalArchiveError,
    LocalDateMismatch,
    ServiceArchive,
    UnknownMunicipality,
)

DAY = date(2026, 12, 13)
GEMEENTEN = {"Meppel": "GM0119", "Amsterdam": "GM0363"}
EVENT = Product(
    "Meppel",
    "Gemeente",
    "Evenementenvergunning",
    "https://www.meppel.nl/direct-regelen/onderwijs-sport-en-vrije-tijd/evenementenvergunning/",
    ("evenementenvergunning",),
    ("particulier", "ondernemer"),
    "Wilt u een evenement organiseren?",
    date(2026, 12, 1),
)


class _Catalog:
    def pages(self, as_of):
        assert as_of == DAY
        yield CatalogPage((EVENT, replace(EVENT, url="http://example.nl")), 1, 3)


def _build(tmp_path):
    path = tmp_path / "loket.zip"
    report = write_service_archive(_Catalog(), GEMEENTEN, path, DAY)
    assert report.opgenomen == 1 and report.gelezen == 3 and report.overgeslagen == 2
    return path


@pytest.mark.parametrize(
    "link",
    [
        "http://example.nl",
        "https://localhost/",
        "https://naam@site.nl",
        "https://site.nl:9100/",
        "https://site.nl/ een",
        "https://site.nl\\plek",
        "https://127.0.0.1",
        "https://[::1]/",
        "javascript:test",
    ],
)
def test_links_are_bounded_public_https_identifiers(link):
    assert not public_service_url(link)


def test_lookup_filters_authority_scope_and_reports_partial_coverage(tmp_path):
    reader = ServiceArchive(_build(tmp_path))
    result = reader.search("buurtfeest", DAY, municipality="gm0119", audience="particulier")
    assert result.loketten[0].url == EVENT.url and result.gemeente == "Meppel"
    assert not reader.search("buurtfeest", DAY, municipality="Amsterdam").loketten
    assert not reader.search("buurtfeest", DAY).loketten
    assert not reader.search("rijbewijs", DAY, municipality="Meppel").loketten
    with pytest.raises(UnknownMunicipality):
        reader.search("buurtfeest", DAY, municipality="Mepp")
    with pytest.raises(LocalDateMismatch):
        reader.search("buurtfeest", date(2026, 12, 12), municipality="Meppel")


def test_archive_rejects_duplicate_imports_and_corrupted_pages(tmp_path):
    path = _build(tmp_path)

    class Doubled(_Catalog):
        def pages(self, as_of):
            yield from super().pages(as_of)
            yield from super().pages(as_of)

    before = path.read_bytes()
    with pytest.raises(CatalogError):
        write_service_archive(Doubled(), GEMEENTEN, path, DAY)
    assert path.read_bytes() == before
    with ZipFile(path) as archive:
        manifest = archive.read("index.json")
    with ZipFile(path, "w") as archive:
        archive.writestr("index.json", manifest)
        archive.writestr("GM0119.json", "[]")
    with pytest.raises(LocalArchiveError):
        ServiceArchive(path).search("buurtfeest", DAY, municipality="Meppel")


def test_service_chat_is_offline_and_cannot_mix_actions(tmp_path):
    app = create_app(HealthContext("test", None), service_archive=ServiceArchive(_build(tmp_path)))
    message = {"messages": [{"role": "user", "content": "Mijn buurtfeest"}]}
    action = {"gemeente": "Meppel", "zoekterm": "buurtfeest", "peildatum": str(DAY)}

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            index = (await api.get("/api/loketten/organisaties")).json()
            assert index["opgenomen"] == 1 and index["overgeslagen"] == 2
            path = "/api/loketten/zoeken"
            direct = await api.post(path, json=action)
            assert direct.status_code == 200 and direct.headers["cache-control"] == "no-store"
            for change, code in [
                ({"adres": "test"}, 422),
                ({"internet": True}, 422),
                ({"organisatie": "test"}, 422),
                ({"gemeente": "Mepp"}, 404),
                ({"peildatum": "2026-12-12"}, 409),
                ({"aantal": True}, 422),
            ]:
                assert (await api.post(path, json=action | change)).status_code == code
            chat = await api.post("/api/chat", json=message | {"loketten": action})
            events = [json.loads(s[6:]) for s in chat.text.splitlines() if s.startswith("data: ")]
            assert events[0]["sources"] == []
            assert events[1]["loketten"] == direct.json()
            assert events[1]["answer"]["status"] == "onzeker" and not events[1]["answer"]["punten"]
            assert events[1]["answer"]["vervolgstappen"][0]["url"] == EVENT.url
            mixed = message | {"loketten": action, "lokale_regels": action}
            assert (await api.post("/api/chat", json=mixed)).status_code == 422
            app.state.service_archive = None
            assert (await api.post(path, json=action)).status_code == 503

    asyncio.run(exercise())


def test_practical_chat_clarifies_before_selecting_a_municipality(tmp_path):
    app = create_app(HealthContext("test", None), service_archive=ServiceArchive(_build(tmp_path)))

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:

            async def ask(*turns, day=DAY):
                body = {
                    "messages": [{"role": "user", "content": q} for q in turns],
                    "peildatum": str(day),
                }
                chat = await api.post("/api/chat", json=body)
                assert chat.status_code == 200
                return [
                    json.loads(s[6:]) for s in chat.text.splitlines() if s.startswith("data: ")
                ][1]

            question = "Waar moet ik mijn buurtfeest melden?"
            for ambiguous in [question, "Ik wil een buurtfeest organiseren in Meppel of Amsterdam"]:
                reply = await ask(ambiguous)
                assert "welke gemeente" in reply["answer"]["samenvatting"]
                assert "loketten" not in reply
            direct = await ask("Hoe vraag ik een evenementenvergunning aan in Meppel?")
            followup = await ask(question, "In de gemeente Meppel.")
            for reply in [direct, followup]:
                assert reply["loketten"]["code"] == "GM0119"
                assert reply["answer"]["vervolgstappen"][0]["url"] == EVENT.url
            stale = await ask("Ik wil een buurtfeest organiseren in Meppel", day=date(2026, 12, 14))
            assert "loketten" not in stale and stale["answer"]["status"] == "onzeker"

    asyncio.run(exercise())


def test_street_party_lookup_prioritizes_reporting_over_related_services(tmp_path):
    class Utrecht:
        def pages(self, as_of):
            # Real titles, abbreviated test records with placeholder URLs.
            titles = (
                "Evenement, gebruik stroompunt aanvragen",
                "Straatfeest, melding doen",
                "Evenement, vergunning aanvragen",
                "Sport- en beweegevenement, subsidie aanvragen",
            )
            yield CatalogPage(
                tuple(
                    replace(
                        EVENT,
                        organisatie="Utrecht",
                        titel=title,
                        url=f"https://example.nl/{index}",
                        productnamen=(),
                        omschrijving="",
                    )
                    for index, title in enumerate(titles)
                ),
                0,
                len(titles),
            )

    path = tmp_path / "utrecht.zip"
    write_service_archive(Utrecht(), {"Utrecht": "GM0344"}, path, DAY)
    result = ServiceArchive(path).search("buurtfeest", DAY, municipality="Utrecht", limit=2)
    assert [row.titel for row in result.loketten] == [
        "Straatfeest, melding doen",
        "Evenement, vergunning aanvragen",
    ]
