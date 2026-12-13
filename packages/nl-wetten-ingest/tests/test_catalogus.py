"""Public catalog pagination and reduced, offline Logius examples."""

from datetime import date

import httpx
import pytest

from nl_wetten_ingest import CatalogError, ProductCatalogClient
from nl_wetten_ingest import catalogus as module

DAY = date(2026, 12, 13)
_URL = "https://www.meppel.nl/direct-regelen/onderwijs-sport-en-vrije-tijd/evenementenvergunning/"
# Reduced SRU sc/945 (Meppel) retrieved 2026-12-13.
_RECORD = f"""
<record><recordData><gzd><originalData><scproduct><meta>
<owmskern><identifier>{_URL}</identifier><title>Evenementenvergunning</title>
<language>nl</language><type>productbeschrijving</type><modified>2026-12-01</modified>
<authority scheme="overheid:Gemeente">Meppel</authority></owmskern>
<owmsmantel><audience>particulier</audience><audience>ondernemer</audience>
<abstract><![CDATA[<p>Wilt u een evenement organiseren?</p><script>test</script>]]></abstract>
</owmsmantel><scmeta><productID>945</productID>
<uniformeProductnaam>evenementenvergunning</uniformeProductnaam></scmeta>
</meta></scproduct></originalData></gzd></recordData><recordPosition>1</recordPosition></record>
"""


def _page(record=_RECORD, count=1):
    return (
        '<searchRetrieveResponse xmlns="http://www.loc.gov/zing/srw/">'
        f"<numberOfRecords>{count}</numberOfRecords><records>{record}</records>"
        "</searchRetrieveResponse>"
    ).encode()


def _load(handler):
    def route(request):
        if 'dcterms.language=="nl-NL"' in request.url.params["query"]:
            return httpx.Response(200, content=_page("", 0))
        return handler(request)

    with httpx.Client(transport=httpx.MockTransport(route)) as client:
        return [p for p in ProductCatalogClient(client, pause_seconds=0).pages(DAY) if p.totaal]


def test_dated_public_query_no_locations_and_plain_text_only():
    def handler(request):
        assert request.url.host == "zoekdienst.overheid.nl"
        assert request.url.params["x-connection"] == "sc"
        assert request.url.params["query"] == (
            'dcterms.language==nl and dcterms.modified>="1900-01-01" '
            'and dcterms.modified<"2026-12-14"'
        )
        return httpx.Response(200, content=_page())

    (page,) = _load(handler)
    (product,) = page.producten
    assert page.totaal == 1 and page.overgeslagen == 0
    assert product.organisatie == "Meppel" and product.soort == "Gemeente"
    assert product.url == _URL and product.omschrijving == "Wilt u een evenement organiseren?"
    assert product.doelgroepen == ("ondernemer", "particulier")


@pytest.mark.parametrize(
    "data",
    [
        b"<!DOCTYPE x>" + _page(),
        b"<invalid>",
        _page(count=2),
        _page(_RECORD.replace("2026-12-01", "2026-12-14")),
        _page(_RECORD.replace(">1</recordPosition>", ">2</recordPosition>")),
    ],
)
def test_bad_pages_stop_the_publication(data):
    with pytest.raises(CatalogError):
        _load(lambda _: httpx.Response(200, content=data))


def test_does_not_infer_missing_authority_or_translate_other_languages():
    data = _page(
        _RECORD.replace("overheid:Gemeente", "other")
        + _RECORD.replace(">nl<", ">en<").replace(">1</recordPosition>", ">2</recordPosition>"),
        2,
    )
    (result,) = _load(lambda _: httpx.Response(200, content=data))
    assert result.producten == () and result.overgeslagen == 2


def test_overlapping_or_changing_pages_never_count_as_a_full_import(monkeypatch):
    monkeypatch.setattr(module, "_PAGE", 1)
    replies = iter([_page(count=2), _page(count=2)])
    with pytest.raises(CatalogError):
        _load(lambda _: httpx.Response(200, content=next(replies)))
    monkeypatch.setattr(module, "_MAX_PARTITION", 1)
    replies = iter([_page(count=2), _page("", 0), _page()])
    with pytest.raises(CatalogError, match="veranderde"):
        _load(lambda _: httpx.Response(200, content=next(replies)))


def test_regional_dutch_tag_uses_a_separate_query():
    def route(request):
        if 'dcterms.language=="nl-NL"' in request.url.params["query"]:
            return httpx.Response(200, content=_page(_RECORD.replace(">nl<", ">nl-NL<")))
        return httpx.Response(200, content=_page("", 0))

    with httpx.Client(transport=httpx.MockTransport(route)) as client:
        pages = list(ProductCatalogClient(client, pause_seconds=0).pages(DAY))
    assert len(pages) == 2 and len(pages[1].producten) == 1
