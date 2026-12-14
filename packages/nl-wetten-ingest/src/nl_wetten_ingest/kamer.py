"""Read-only KOOP search and document access. Never follow record-supplied URLs."""

import asyncio
import re
from dataclasses import dataclass
from datetime import date
from xml.etree import ElementTree as ET

import httpx

from nl_wetten_ingest.bwb import USER_AGENT

_SRU = "https://repository.overheid.nl/sru"
_PUBLICATIONS = "https://zoek.officielebekendmakingen.nl"
_ID = re.compile(r"kst-([0-9]{5})-([1-9][0-9]{0,3})")
_CHAMBER = "Tweede Kamer der Staten-Generaal"


class PublicationError(Exception):
    """The official service is unavailable or the response cannot be trusted."""


@dataclass(frozen=True)
class Publication:
    identifier: str
    title: str
    kind: str
    published: date
    category: str = ""

    @property
    def is_bill(self) -> bool:
        # Letters and amendments can mention a bill in their document title.
        return (
            re.match(
                r"^(?:(?:nader )?gewijzigd |origineel )?(?:initiatief)?voorstel van wet\b",
                self.kind,
                re.IGNORECASE,
            )
            is not None
        )

    @property
    def url(self) -> str:
        return f"{_PUBLICATIONS}/{self.identifier}.html"


@dataclass(frozen=True)
class Paper:
    publication: Publication
    body: str


def _text(node: ET.Element, path: str) -> str:
    return " ".join((node.findtext(path) or "").split())


def _records(root: ET.Element, as_of: date) -> list[Publication]:
    if root.find("{*}numberOfRecords") is None or root.find(".//{*}diagnostic") is not None:
        raise PublicationError
    found: dict[str, Publication] = {}
    for item in root.iterfind(".//{*}originalData"):
        identifier = _text(item, ".//{*}identifier")
        match = _ID.fullmatch(identifier)
        if not match or _text(item, ".//{*}creator") != _CHAMBER:
            continue
        if _text(item, ".//{*}dossiernummer") != match[1]:
            continue
        title = _text(item, ".//{*}dossiertitel")
        kind = _text(item, ".//{*}documenttitel")
        try:
            published = date.fromisoformat(_text(item, ".//{*}available"))
        except ValueError:
            continue
        if title and kind and published <= as_of:
            category = _text(item, ".//{*}subrubriek")
            found[identifier] = Publication(
                identifier, title[:500], kind[:400], published, category
            )
    return list(found.values())


def _body(root: ET.Element, identifier: str) -> str:
    match = _ID.fullmatch(identifier)
    paper = root.find("./kamerstuk/stuk")
    if (
        not match
        or paper is None
        or _text(root, "./kamerstuk/kamerstukkop/tekstregel[@inhoud='kamernummer']") != "2"
        or _text(root, "./kamerstuk/dossier/dossiernummer/dossiernr").replace(" ", "") != match[1]
        or _text(paper, "./stuknr/ondernummer") != match[2]
    ):
        raise PublicationError
    parts = [
        " ".join(" ".join(child.itertext()).split())
        for child in paper
        if child.tag not in {"stuknr", "titel", "ondertekening"}
    ]
    text = " ".join(parts).strip()
    if not text:
        raise PublicationError
    return text


class KamerClient:
    """Bounded, stateless access to Dutch parliamentary papers."""

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def _bytes(self, url: str, params: dict[str, str] | None = None) -> bytes:
        try:
            async with (
                asyncio.timeout(12),
                httpx.AsyncClient(
                    transport=self._transport,
                    headers={"User-Agent": USER_AGENT},
                    timeout=8,
                    follow_redirects=False,
                ) as client,
                client.stream("GET", url, params=params) as response,
            ):
                response.raise_for_status()
                data = bytearray()
                async for block in response.aiter_bytes(chunk_size=65536):
                    if len(data) + len(block) > 5_000_000:
                        raise PublicationError
                    data.extend(block)
            return bytes(data)
        except (httpx.HTTPError, TimeoutError) as exc:
            raise PublicationError from exc

    async def _read(self, url: str, params: dict[str, str] | None = None) -> ET.Element:
        try:
            xml = (await self._bytes(url, params)).decode("utf-8-sig")
            if "<!DOCTYPE" in xml or "\x00" in xml:
                raise PublicationError
            return ET.fromstring(xml)
        except (UnicodeError, ET.ParseError) as exc:
            raise PublicationError from exc

    async def _search(self, condition: str, as_of: date) -> list[Publication]:
        root = await self._read(
            _SRU,
            {
                "operation": "searchRetrieve",
                "version": "2.0",
                "maximumRecords": "25",
                "query": f"c.product-area==officielepublicaties AND {condition}",
            },
        )
        return _records(root, as_of)

    async def find(self, terms: str, as_of: date, *, bills_only: bool) -> list[Publication]:
        words = " ".join(terms.split())
        if not re.fullmatch(r"[\w -]{2,80}", words) or not any(c.isalnum() for c in words):
            raise ValueError("Invalid public search terms")
        if re.fullmatch(r"[0-9]{2} ?[0-9]{3}", words):
            dossier = words.replace(" ", "")
            query = f'c.content-area=="officielepublicaties/kst/{dossier}"'
            if bills_only:
                query += ' AND dt.title all "voorstel wet"'
        else:
            title = f"voorstel wet {words}" if bills_only else words
            query = f'dt.type=="Kamerstuk" AND dt.title all "{title}"'
        records = await self._search(query + " sortBy dt.date/sort.descending", as_of)
        return [r for r in records if not bills_only or r.is_bill][:10]

    async def papers(self, identifier: str, as_of: date) -> list[Paper]:
        """Get the selected text and, where available, proposal and explanatory notes."""
        match = _ID.fullmatch(identifier)
        if not match:
            raise ValueError("Invalid document number")
        ids = list(dict.fromkeys([identifier, f"kst-{match[1]}-2", f"kst-{match[1]}-3"]))
        condition = " OR ".join(f'dt.identifier=="{value}"' for value in ids)
        records = {r.identifier: r for r in await self._search(f"({condition})", as_of)}
        if identifier not in records:
            return []

        async def download(key: str) -> Paper | None:
            try:
                root = await self._read(f"{_PUBLICATIONS}/{key}.xml")
                return Paper(records[key], _body(root, key))
            except PublicationError:
                if key == identifier:
                    raise
                return None

        papers = await asyncio.gather(*(download(key) for key in ids if key in records))
        return [paper for paper in papers if paper is not None]
