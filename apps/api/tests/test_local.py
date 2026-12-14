"""Offline cross-municipality boundaries from import through API serialization."""

import asyncio
import json
from datetime import date
from zipfile import ZipFile

import httpx
import pytest

from nl_wetten_ingest import CvdrError, LocalArticle, LocalRegulation, UnsupportedLayout
from wetvia.api import create_app
from wetvia.api.deps import HealthContext
from wetvia.ingest import write_local_archive
from wetvia.retrieval import (
    LocalArchive,
    LocalArchiveError,
    LocalDateMismatch,
    UnknownMunicipality,
)

DAY = date(2026, 12, 13)
START = date(2026, 11, 24)
# https://lokaleregelgeving.overheid.nl/CVDR72510/58
SOURCE = LocalRegulation(
    "CVDR72510_58", "Amsterdam", "Algemene Plaatselijke Verordening 2008", START, None, START
)
EXCERPT = LocalArticle(
    "Artikel 2.40 Vergunningplicht evenement",
    "Hoofdstuk 2 Orde en veiligheid",
    "1. Het is verboden zonder vergunning van de burgemeester een evenement te houden.",
)


class _Client:
    def municipalities(self):
        return {"Amsterdam": "GM0363", "Utrecht": "GM0344"}

    def discover(self, day):
        assert day == DAY
        return [SOURCE]

    def discover_subjects(self, day):
        assert day == DAY
        return []

    def articles(self, record, day):
        assert record == SOURCE and day == DAY
        return [EXCERPT]


def _archive(tmp_path):
    path = tmp_path / "gemeenten.zip"
    report = write_local_archive(_Client(), path, DAY, pause_seconds=0)
    assert report.zonder_tekst == ("Utrecht",)
    assert report.artikelen == report.regelingen == 1
    return path


def test_snapshot_scopes_by_exact_code_name_and_date(tmp_path):
    archive = LocalArchive(_archive(tmp_path))
    result = archive.search("  AMSTERDAM  ", "Ik wil een buurtfeest houden", DAY)
    same = archive.search("gm0363", "Artikel 2:40", DAY)
    assert result.treffers == same.treffers
    assert result.treffers[0].tekst == EXCERPT.tekst
    assert result.treffers[0].bron.url == SOURCE.url
    assert archive.search("Amsterdam", "Artikel 2:4", DAY).totaal == 0
    assert not archive.search("Utrecht", "evenement", DAY).treffers
    with pytest.raises(UnknownMunicipality):
        archive.search("Amster", "evenement", DAY)
    with pytest.raises(LocalDateMismatch):
        archive.search("Amsterdam", "evenement", START)


@pytest.mark.parametrize("error", [CvdrError("uitval"), UnsupportedLayout("geen tekst")])
def test_failed_rebuild_does_not_replace_a_usable_file(tmp_path, error):
    path = _archive(tmp_path)
    before = path.read_bytes()

    class Failed(_Client):
        def articles(self, record, day):
            raise error

    with pytest.raises(CvdrError):
        write_local_archive(Failed(), path, DAY, pause_seconds=0)
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


def test_archive_rejects_tampered_text_and_cannot_use_an_expired_version(tmp_path):
    path = _archive(tmp_path)
    with ZipFile(path) as z:
        manifest = json.loads(z.read("index.json"))
    with ZipFile(path, "w") as z:
        z.writestr("index.json", json.dumps(manifest))
        z.writestr(SOURCE.identifier + ".json", b"[]")
    with pytest.raises(LocalArchiveError):
        LocalArchive(path).search("Amsterdam", "buurtfeest", DAY)
    manifest["regelingen"][0]["tot_exclusief"] = DAY.isoformat()
    with ZipFile(path, "w") as z:
        z.writestr("index.json", json.dumps(manifest))
    with pytest.raises(LocalArchiveError):
        LocalArchive(path).directory()


def test_public_api_and_chat_can_search_without_model_or_network(tmp_path):
    app = create_app(HealthContext("test", None), local_archive=LocalArchive(_archive(tmp_path)))
    action = {"gemeente": "Amsterdam", "zoekterm": "buurtfeest", "peildatum": DAY.isoformat()}
    post = {"messages": [{"role": "user", "content": "Een testvraag."}], "lokale_regels": action}

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/vergunning/gemeenten")
            assert response.json()["gemeenten"] == _Client().municipalities()
            url = "/api/vergunning/lokaal"
            result = await client.post(url, json=action)
            assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
            assert result.json()["treffers"][0]["tekst"] == EXCERPT.tekst
            for change, code in [
                ({"gemeente": "Onbekend"}, 404),
                ({"peildatum": "2012-01-01"}, 409),
                ({"aantal": True}, 422),
                ({"internet": True}, 422),
                ({"adres": "test"}, 422),
                ({"zoekterm": "  "}, 422),
            ]:
                assert (await client.post(url, json=action | change)).status_code == code
            chat = await client.post("/api/chat", json=post)
            events = [
                json.loads(line[6:]) for line in chat.text.splitlines() if line.startswith("data: ")
            ]
            assert [e["type"] for e in events] == ["sources", "answer", "done"]
            assert events[0]["sources"] == []
            assert events[1]["lokale_regels"] == result.json()
            assert events[1]["answer"]["status"] == "onzeker"
            assert events[1]["answer"]["vervolgstappen"][0]["url"] == SOURCE.url
            other = {"internet": True, "vanaf": "2026-12-01", "peildatum": DAY.isoformat()}
            for change in [{"kamer_overzicht": other}, {"peildatum": "2012-01-01"}]:
                assert (await client.post("/api/chat", json=post | change)).status_code == 422
            app.state.local_archive = None
            assert (await client.post(url, json=action)).status_code == 503
            assert (await client.post("/api/chat", json=post)).status_code == 503

    asyncio.run(exercise())


def test_subject_priority_and_explicit_version_stay_within_the_municipality(tmp_path):
    # https://lokaleregelgeving.overheid.nl/CVDR323217/2
    from wetvia.retrieval import UnknownLocalSource

    trees = LocalRegulation(
        "CVDR323217_2",
        "Amsterdam",
        "Bomenverordening 2014",
        date(2016, 10, 6),
        None,
        date(2018, 1, 30),
        "bomenverordening",
    )
    ban = LocalArticle(
        "Artikel 3 Verbod om te vellen",
        "",
        "1. Het is verboden zonder vergunning of jaarvergunning van het college een "
        "houtopstand te vellen of te doen vellen.",
    )

    class SubjectClient(_Client):
        def discover_subjects(self, day):
            return [trees]

        def articles(self, record, day):
            return [ban] if record == trees else super().articles(record, day)

    path = tmp_path / "themes.zip"
    report = write_local_archive(SubjectClient(), path, DAY, pause_seconds=0)
    assert report.regelingen == 2
    archive = LocalArchive(path)
    for query in ("Mag ik een boom in mijn tuin kappen?", "kapvergunning", "artikel 3"):
        result = archive.search("Amsterdam", query, DAY)
        assert result.treffers[0].bron.identifier == trees.identifier
    assert not archive.search("Amsterdam", "artikel 3 APV", DAY).treffers
    assert not archive.search("Amsterdam", "artikel 3", DAY, identifier=SOURCE.identifier).treffers
    with pytest.raises(UnknownLocalSource):
        archive.search("Utrecht", "artikel 3", DAY, identifier=trees.identifier)
