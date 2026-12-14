"""Logius Samenwerkende Catalogi via its public SRU 1.2 service.

The service publishes navigation metadata. A modification date is not a
validity interval and a description is not an authoritative legal provision.
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

import httpx

from nl_wetten_ingest.bwb import USER_AGENT

_CATALOG = "https://zoekdienst.overheid.nl/sru/Search"
_PAGE = 250
# Stay below the service's deep-pagination limit by subdividing the date range.
_MAX_PARTITION = 7500
_MAX_BYTES = 12_000_000


class CatalogError(RuntimeError):
    """The catalog cannot be read consistently."""


@dataclass(frozen=True)
class Product:
    organisatie: str
    soort: str
    titel: str
    url: str
    productnamen: tuple[str, ...]
    doelgroepen: tuple[str, ...]
    omschrijving: str
    gewijzigd: date


@dataclass(frozen=True)
class CatalogPage:
    producten: tuple[Product, ...]
    overgeslagen: int
    totaal: int


class _PlainText(HTMLParser):
    """The abstract is often HTML inside a CDATA section. Store text only."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pieces: list[str] = []
        self._ignore = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._ignore = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._ignore = False

    def handle_data(self, data: str) -> None:
        if not self._ignore:
            self.pieces.append(data)


def _description(text: str) -> str:
    parser = _PlainText()
    try:
        parser.feed(text)
        parser.close()
    except (AssertionError, ValueError):
        return ""
    value = " ".join(" ".join(parser.pieces).split())
    if "<" in value or ">" in value:
        return ""
    if len(value) > 600:
        return value[:599].rsplit(" ", 1)[0] + "…"
    return value


def _text(node: ET.Element | None) -> str:
    return "" if node is None else " ".join(" ".join(node.itertext()).split())


def _product(record: ET.Element, start: date, stop: date) -> Product | None:
    meta = record.find("{*}recordData/{*}gzd/{*}originalData/{*}scproduct/{*}meta")
    if meta is None:
        return None
    core = meta.find("{*}owmskern")
    if core is None:
        return None
    authority = core.find("{*}authority")
    kind = authority.get("scheme", "") if authority is not None else ""
    if (
        not re.fullmatch(r"overheid:[A-Za-z]{2,60}", kind)
        or not _text(authority)
        or _text(core.find("{*}language")).casefold() not in {"nl", "nl-nl"}
        or _text(core.find("{*}type")) != "productbeschrijving"
    ):
        return None
    try:
        modified = date.fromisoformat(_text(core.find("{*}modified")))
    except ValueError:
        return None
    if not start <= modified < stop:
        raise CatalogError("Product buiten het opgevraagde wijzigingsvenster.")
    title = _text(core.find("{*}title"))
    url = _text(core.find("{*}identifier"))
    if not title or len(title) > 500 or not url:
        return None
    names = meta.findall("{*}scmeta/{*}uniformeProductnaam")
    audiences = meta.findall("{*}owmsmantel/{*}audience")
    return Product(
        organisatie=_text(authority),
        soort=kind.removeprefix("overheid:"),
        titel=title,
        url=url,
        productnamen=tuple(sorted({_text(n) for n in names if _text(n)})),
        doelgroepen=tuple(sorted({_text(n) for n in audiences if _text(n)})),
        omschrijving=_description(_text(meta.find("{*}owmsmantel/{*}abstract"))),
        gewijzigd=modified,
    )


class ProductCatalogClient:
    """Download only national, date-partitioned queries, never a user's search terms."""

    def __init__(self, client: httpx.Client, *, pause_seconds: float = 0.65) -> None:
        self._client = client
        self._pause = pause_seconds

    def _fetch(self, start: date, stop: date, position: int, language: str) -> bytes:
        query = (
            f'dcterms.language=={language} and dcterms.modified>="{start}" '
            f'and dcterms.modified<"{stop}"'
        )
        params = {
            "operation": "searchRetrieve",
            "version": "1.2",
            "x-connection": "sc",
            "query": query,
            "maximumRecords": str(_PAGE),
            "startRecord": str(position),
        }
        for attempt in range(3):
            time.sleep(self._pause if not attempt else 2**attempt)
            try:
                with self._client.stream(
                    "GET",
                    _CATALOG,
                    params=params,
                    timeout=40,
                    follow_redirects=False,
                    headers={"Accept": "application/xml", "User-Agent": USER_AGENT},
                ) as response:
                    response.raise_for_status()
                    payload = bytearray()
                    for block in response.iter_bytes(chunk_size=65536):
                        if len(payload) + len(block) > _MAX_BYTES:
                            raise CatalogError("Te grote cataloguspagina.")
                        payload.extend(block)
                    return bytes(payload)
            except httpx.HTTPError as exc:
                if attempt == 2:
                    raise CatalogError("De Samenwerkende Catalogi zijn niet bereikbaar.") from exc
        raise AssertionError("unreachable")

    def _page(self, start: date, stop: date, position: int, language: str) -> CatalogPage:
        data = self._fetch(start, stop, position, language)
        if b"<!DOCTYPE" in data or b"\x00" in data:
            raise CatalogError("Onverwachte XML-opmaak van de catalogus.")
        try:
            root = ET.fromstring(data)
        except ET.ParseError as exc:
            raise CatalogError("Ongeldige catalogus-XML.") from exc
        total = _text(root.find("{*}numberOfRecords"))
        rows = root.findall("{*}records/{*}record")
        if (
            root.tag != "{http://www.loc.gov/zing/srw/}searchRetrieveResponse"
            or root.find(".//{*}diagnostic") is not None
            or not re.fullmatch(r"[0-9]{1,6}", total)
            or len(rows) != min(_PAGE, int(total) - position + 1)
            or any(
                _text(row.find("{*}recordPosition")) != str(i)
                for i, row in enumerate(rows, position)
            )
        ):
            raise CatalogError("Onvolledige cataloguspagina of verschoven paginering.")
        products = tuple(p for row in rows if (p := _product(row, start, stop)) is not None)
        return CatalogPage(products, len(rows) - len(products), int(total))

    def _range(self, start: date, stop: date, language: str) -> Iterator[CatalogPage]:
        page = self._page(start, stop, 1, language)
        if page.totaal > _MAX_PARTITION:
            pivot = max(start + timedelta(days=(stop - start).days // 2), date(stop.year - 1, 1, 1))
            if not start < pivot < stop:
                raise CatalogError("Te veel producten in één dagvenster.")
            count = 0
            for lower, upper in ((start, pivot), (pivot, stop)):
                for part in self._range(lower, upper, language):
                    count += len(part.producten) + part.overgeslagen
                    yield part
            if count != page.totaal:
                raise CatalogError("De catalogus veranderde tijdens het ophalen.")
            return
        yield page
        for position in range(1 + _PAGE, page.totaal + 1, _PAGE):
            other = self._page(start, stop, position, language)
            if other.totaal != page.totaal:
                raise CatalogError("Het aantal catalogusproducten is veranderd.")
            yield other

    def pages(self, as_of: date) -> Iterator[CatalogPage]:
        """Consume to exhaustion before publishing the archive."""
        if as_of < date(1900, 1, 1) or as_of == date.max:
            raise ValueError("Ongeldige peildatum.")
        # SRU exact matching distinguishes "nl" from the regional "nl-NL" tag.
        for language in ("nl", '"nl-NL"'):
            yield from self._range(date(1900, 1, 1), as_of + timedelta(days=1), language)
