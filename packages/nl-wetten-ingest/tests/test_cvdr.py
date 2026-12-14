"""CVDR version and municipality boundaries using reduced official examples."""

from datetime import date

import httpx
import pytest

from nl_wetten_ingest import CvdrClient, CvdrError, UnsupportedLayout, parse_local_articles

_DAY = date(2026, 12, 13)
# Extracts from https://lokaleregelgeving.overheid.nl/CVDR72510/58
_META = """<meta>
<owmskern><identifier>CVDR72510_58</identifier><title>Algemene Plaatselijke Verordening 2008</title>
<creator scheme="overheid:Gemeente">Amsterdam</creator><modified>2026-11-24</modified></owmskern>
<cvdripm><inwerkingtredingDatum>2026-11-24</inwerkingtredingDatum>
<uitwerkingtredingDatum/><indeling>verordening</indeling></cvdripm></meta>"""
_SENTENCE = "Het is verboden zonder vergunning van de burgemeester een evenement te houden."
_ARTICLE = (
    "<artikel><kop><titel>Artikel 2.40 <vet>Vergunningplicht evenement</vet></titel></kop>"
    f'<lid><lijst><li nr="1."><al>{_SENTENCE}</al></li></lijst></lid></artikel>'
)


def _xml(body: str, meta: str = _META) -> bytes:
    return (
        f"<cvdr>{meta}<body><regeling><regeling-tekst>{body}</regeling-tekst>"
        "</regeling></body></cvdr>"
    ).encode()


def _records(*metadata: str) -> bytes:
    records = "".join(f"<record><recordData>{m}</recordData></record>" for m in metadata)
    return (
        f"<searchRetrieveResponse><numberOfRecords>{len(metadata)}</numberOfRecords>"
        f"<records>{records}</records></searchRetrieveResponse>"
    ).encode()


def _source():
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=_records(_META)))
    ) as client:
        return next(CvdrClient(client).discover(_DAY))


def test_filters_expired_future_other_authorities_and_unrelated_ordinances():
    end = _META.replace(
        "<uitwerkingtredingDatum/>",
        "<uitwerkingtredingDatum>2026-12-13</uitwerkingtredingDatum>",
    )
    future = _META.replace("2026-11-24", "2026-12-14")
    foreign = _META.replace("overheid:Gemeente", "overheid:Provincie")
    unrelated = _META.replace("Algemene Plaatselijke Verordening 2008", "Onverwante testtitel")
    record = _META + "<publicatieurl_xml>https://example.invalid/</publicatieurl_xml>"

    def handler(request):
        assert request.url.params["x-connection"] == "CVDR"
        query = request.url.params["query"]
        assert 'overheidrg.datumGeldendOp="2026-12-13"' in query
        assert "Amsterdam" not in query
        return httpx.Response(200, content=_records(end, future, foreign, unrelated, record))

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        found = list(CvdrClient(client).discover(_DAY))
    assert found == [_source()]
    assert found[0].xml_url == (
        "https://repository.officiele-overheidspublicaties.nl/cvdr/CVDR72510/58/xml/CVDR72510_58.xml"
    )
    assert found[0].url == "https://lokaleregelgeving.overheid.nl/CVDR72510/58"


def test_excludes_commentary_annexes_and_repealed_text_and_preserves_numbers():
    commentary = f"<hoofdstuk><kop>Toelichting</kop>{_ARTICLE}</hoofdstuk>"
    annex = f"<bijlage>{_ARTICLE}</bijlage>"
    expired = "<artikel><kop>Test</kop><al>[Vervallen]</al></artikel>"
    data = _xml(_ARTICLE + commentary + annex + expired)
    results = parse_local_articles(data, _source(), _DAY)
    assert len(results) == 1
    assert results[0].kop == "Artikel 2.40 Vergunningplicht evenement"
    assert results[0].tekst == "1. " + _SENTENCE
    assert results[0].structuur == "artikel"


def test_legacy_paragraph_boundaries_exclude_annexes_and_table_of_contents():
    heading = "<al>Artikel 2.40 Vergunningplicht evenement</al>"
    paragraph = f"<al>{_SENTENCE}</al>"
    data = _xml(
        "<structuurtekst>"
        + heading * 11
        + (heading + paragraph) * 10
        + "<al>Toelichting</al>"
        + heading
        + paragraph
        + "</structuurtekst>"
    )
    articles = parse_local_articles(data, _source(), _DAY)
    assert len(articles) == 10
    assert {a.structuur for a in articles} == {"alineakop"}
    assert {a.tekst for a in articles} == {_SENTENCE}
    with pytest.raises(UnsupportedLayout):
        parse_local_articles(_xml("<bijlage>" + _ARTICLE + "</bijlage>"), _source(), _DAY)


@pytest.mark.parametrize(
    "xml",
    [
        _xml(_ARTICLE, _META.replace("Amsterdam", "Utrecht")),
        _xml(_ARTICLE, _META.replace("_58", "_57")),
        _xml(_ARTICLE, _META.replace("2026-11-24", "2026-11-25")),
        b"<!DOCTYPE cvdr>" + _xml(_ARTICLE),
        b"<broken>",
    ],
)
def test_inconsistent_metadata_or_invalid_xml_cannot_be_used(xml):
    with pytest.raises(CvdrError):
        parse_local_articles(xml, _source(), _DAY)


@pytest.mark.parametrize("data", [_records(_META, _META), b"<diagnostic/>", _records()])
def test_missing_duplicate_or_malformed_pages_do_not_replace_a_snapshot(data):
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, content=data))
        ) as client,
        pytest.raises(CvdrError),
    ):
        list(CvdrClient(client).discover(_DAY))


def test_a_page_that_shifts_during_reading_is_read_again():
    responses = iter([_records(_META, _META), _records(_META)])
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=next(responses)))
    ) as client:
        assert [r.identifier for r in CvdrClient(client).discover(_DAY)] == ["CVDR72510_58"]


def test_pdok_uses_a_fixed_host_and_normalizes_the_official_name():
    def handler(request):
        assert request.url.host == "api.pdok.nl"
        second = "cursor" in request.url.params
        name, code = ("Amsterdam", "GM0363") if second else ("Hengelo (O)", "GM0164")
        return httpx.Response(
            200,
            json={
                "features": [{"properties": {"naam": name, "identificatie": code}}],
                "links": []
                if second
                else [{"rel": "next", "href": "https://example.invalid/?cursor=page-two"}],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert CvdrClient(client).municipalities() == {"Hengelo": "GM0164", "Amsterdam": "GM0363"}


def test_inline_legacy_headings_keep_the_text_and_do_not_split_references():
    # Cross-references from CVDR697706/1 must never become article titles.
    inline = (
        f"<al><onderstreept>Artikel 2.40 Vergunningplicht evenement</onderstreept>{_SENTENCE}</al>"
    )
    refs = (
        "<al>artikel 7:274c tot en met 7:274f van het Burgerlijk Wetboek;</al>"
        "<al>artikel 7:271, eerste lid, onder a, van het Burgerlijk Wetboek, óf</al>"
    )
    data = _xml("<structuurtekst>" + (inline + refs) * 10 + "</structuurtekst>")
    entries = parse_local_articles(data, _source(), _DAY)
    assert len(entries) == 10
    assert all(
        e.kop == "Artikel 2.40 Vergunningplicht evenement"
        and e.tekst.startswith(_SENTENCE)
        and "artikel 7:274c" in e.tekst
        and "artikel 7:271" in e.tekst
        for e in entries
    )


def test_does_not_read_an_unverified_preamble_or_orphaned_attachments():
    contents = f"<al>Artikel 2.40 Vergunningplicht evenement</al><al>{_SENTENCE}</al>"
    data = _xml("").replace(
        b"<regeling-tekst>",
        ("<aanhef>" + contents * 12 + "</aanhef><regeling-tekst>").encode(),
    )
    with pytest.raises(UnsupportedLayout):
        parse_local_articles(data, _source(), _DAY)
