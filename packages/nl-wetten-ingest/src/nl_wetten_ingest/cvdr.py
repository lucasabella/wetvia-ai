"""Conservative APV discovery and extraction for dated, municipality-specific snapshots."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree as ET

import httpx

from nl_wetten_ingest.bwb import SRU_URL, USER_AGENT

_CVDR_ID = re.compile(r"CVDR([0-9]{1,10})_([1-9][0-9]{0,5})")
_PRIMARY = re.compile(
    r"^(?:de )?(?:algemene plaatselijk[e]? verordening|algemene politieverordening|"
    r"apv\b)|\binhoudende algemene plaatselijke verordening\b",
    re.I,
)
_OTHER = re.compile(
    r"\b(?:uitvoeringsbesluit(?:en)?|aanwijzingsbesluit(?:en)?|wijzigingsbesluit(?:en)?)\b", re.I
)
_SUBJECT_SEARCH = (
    "evenementenverordening bomenverordening standplaatsenverordening marktverordening "
    "terrasverordening kapverordening reclameverordening leefomgeving evenementenbeleid "
    "havenverordening bomenregeling marktreglement uitwegenverordening terrassenverordening "
    "horecaverordening exploitatieverordening parkeerverordening huisvestingsverordening "
    "erfgoedverordening monumentenverordening kapbeleid evenementenvergunning geluidsverordening"
)
_SUBJECT = re.compile(
    r"^(?:regionale )?("
    + "|".join(t for t in _SUBJECT_SEARCH.split() if t.endswith("verordening"))
    + r"|verordening (?:voor de )?fysieke leefomgeving)\b",
    re.I,
)
_NON_CONSOLIDATED = re.compile(r"\b(?:ontwerp|intrekking|nadere regels?|beleidsregels?)\b", re.I)
_SKIPPED = frozenset({"toelichting", "bijlage", "noot", "voetnoot", "ondertekening"})
_TITLE_SKIP = re.compile(r"\b(?:toelichting|bijlage|commentaar)\b", re.I)
_REPEALED = re.compile(r"^\W*(?:vervallen|gereserveerd|ingetrokken|geschrapt)\b", re.I)
# Three municipalities publish the corresponding provisions under a different title.
# A work ID identifies all versions. Do not select a fixed version across dates.
_OTHER_TITLES = {
    "CVDR664816": ("Leudal", "Algemene verordening gemeente Leudal"),
    "CVDR660546": ("Simpelveld", "Verordening openbare orde en veiligheid"),
    "CVDR754638": ("Eijsden-Margraten", "Algemene verordening gemeente Eijsden-Margraten"),
}
_PAGE = 25
_ATTEMPTS = 3
_MAX_BYTES = 8_000_000
_PDOK = (
    "https://api.pdok.nl/kadaster/brk-bestuurlijke-gebieden/ogc/v1/collections/gemeentegebied/items"
)


class CvdrError(RuntimeError):
    """The source is unavailable or the requested version could not be verified."""


class _DuplicateRecord(CvdrError):
    pass


class UnsupportedLayout(CvdrError):
    """The metadata matches, but the article boundaries cannot be determined."""


@dataclass(frozen=True)
class LocalRegulation:
    identifier: str
    gemeente: str
    titel: str
    vanaf: date
    tot_exclusief: date | None
    gewijzigd: date
    categorie: str = "algemene verordening"
    legacy_xml: bool = field(default=False, compare=False, repr=False)

    @property
    def url(self) -> str:
        return "https://lokaleregelgeving.overheid.nl/" + self.identifier.replace("_", "/")

    @property
    def xml_url(self) -> str:
        if not _CVDR_ID.fullmatch(self.identifier):
            raise CvdrError("Onbekend CVDR-nummer.")
        work, version = self.identifier.split("_")
        filename = self.identifier.removeprefix("CVDR") if self.legacy_xml else self.identifier
        return (
            f"https://repository.officiele-overheidspublicaties.nl/cvdr/{work}/{version}/"
            f"xml/{filename}.xml"
        )


@dataclass(frozen=True)
class LocalArticle:
    kop: str
    pad: str
    tekst: str
    structuur: str = "artikel"


def _text(node: ET.Element | None) -> str:
    return "" if node is None else " ".join(" ".join(node.itertext()).split())


def _xml(data: bytes) -> ET.Element:
    try:
        if len(data) > _MAX_BYTES or b"<!DOCTYPE" in data or b"\x00" in data:
            raise CvdrError("Onverwachte XML.")
        return ET.fromstring(data.decode("utf-8-sig"))
    except (UnicodeError, ET.ParseError) as exc:
        raise CvdrError("Ongeldige CVDR-XML.") from exc


def _metadata(record: ET.Element, as_of: date) -> LocalRegulation | None:
    core = record.find(".//{*}owmskern")
    meta = record.find(".//{*}cvdripm")
    if core is None or meta is None:
        return None
    key = _text(core.find("{*}identifier"))
    if _tag(record) == "cvdr" and re.fullmatch(r"[0-9]+_[0-9]+", key):
        key = "CVDR" + key
    creator = core.find("{*}creator")
    name = _text(creator)
    title = _text(core.find("{*}title"))
    alias = _text(record.find(".//{*}owmsmantel/{*}alternative"))
    category = "algemene verordening"
    subject = _SUBJECT.search(title) or _SUBJECT.search(alias)
    if subject and not _NON_CONSOLIDATED.search(title):
        category = subject[1].casefold().replace("voor de ", "")
    if (
        creator is None
        or creator.get("scheme") != "overheid:Gemeente"
        or not name
        or not title
        or not _CVDR_ID.fullmatch(key)
        or (
            category == "algemene verordening"
            and not any(_PRIMARY.search(t) for t in (title, alias))
            and _OTHER_TITLES.get(key.partition("_")[0]) != (name, title)
        )
        or _OTHER.search(title)
    ):
        return None
    try:
        start = date.fromisoformat(_text(meta.find("{*}inwerkingtredingDatum")))
        end_text = _text(meta.find("{*}uitwerkingtredingDatum"))
        end = date.fromisoformat(end_text) if end_text else None
        modified = datetime.fromisoformat(_text(core.find("{*}modified"))).date()
    except ValueError:
        return None
    # In CVDR the withdrawal date is the first day the version no longer applies.
    if start > as_of or (end is not None and end <= as_of):
        return None
    # Older files may omit the CVDR prefix. Derive the entire URL ourselves.
    xml_link = _text(record.find(".//{*}publicatieurl_xml"))
    legacy = xml_link.endswith(f"/xml/{key.removeprefix('CVDR')}.xml")
    return LocalRegulation(key, name, title, start, end, modified, category, legacy)


def _tag(node: ET.Element) -> str:
    return node.tag.split("}")[-1]


def _content(node: ET.Element) -> str:
    """Keep number attributes and inline text, excluding editorial notes."""

    def pieces(item: ET.Element) -> Iterator[str]:
        if _tag(item) in _SKIPPED:
            return
        if _tag(item) == "li" and item.get("nr"):
            yield str(item.get("nr"))
        if item.text:
            yield item.text
        for child in item:
            yield from pieces(child)
            if child.tail:
                yield child.tail

    return " ".join(" ".join(pieces(node)).split())


def _lines(node: ET.Element) -> Iterator[str]:
    """Preserve list markers, including those represented only by XML attributes."""
    tag = _tag(node)
    if tag in _SKIPPED:
        return
    if tag in {"al", "tussenkop", "kop", "lidnr", "nr", "label", "titel"}:
        # Some old editions put an underlined heading and the entire article
        # body in the same paragraph. Keep the rest of the text intact.
        if tag == "al" and len(node) and _tag(node[0]) in {"onderstreept", "vet"}:
            heading = _content(node[0])
            full = _content(node)
            if _LOOSE_ARTICLE.match(heading) and full.startswith(heading + " "):
                yield heading
                yield full[len(heading) + 1 :]
                return
        yield _content(node)
        return
    if tag == "li" and node.get("nr"):
        yield str(node.get("nr"))
    for item in node:
        yield from _lines(item)


_LOOSE_ARTICLE = re.compile(
    r"^(?:artikel|art\.)\s+([0-9]+(?:[.:][0-9]+)*[a-z]?)\b(?![.:]\d)"
    r"(?!\s*,|\s+(?:van|is van|wordt|tot en met|en|eerste|tweede|derde|vierde|vijfde|lid|onder)\b)",
    re.I,
)
_LOOSE_END = re.compile(
    r"^(?:(?:artikelsgewijze|algemene)\s+)?(?:toelichting|bijlage(?! bij artikel)|ondertekening|"
    r"aldus (?:vastgesteld|besloten))\b",
    re.I,
)


def _paragraph_articles(body: ET.Element) -> list[LocalArticle]:
    """Legacy exports sometimes store a complete ordinance in one element.

    Never match an article number in the middle of prose. Stop before commentary
    and discard entries without a body (notably tables of contents).
    """
    parsed: list[LocalArticle] = []
    heading = ""
    paragraphs: list[str] = []

    def emit() -> None:
        text = "\n".join(paragraphs).strip()
        if (
            heading
            and len(text) > 10
            and not _REPEALED.search(text)
            and not re.search(r"\b(?:vervallen|gereserveerd|ingetrokken)\b", heading, re.I)
        ):
            parsed.append(LocalArticle(heading, "", text, "alineakop"))

    for line in _lines(body):
        if not line:
            continue
        if _LOOSE_END.search(line):
            if parsed or (heading and paragraphs):
                break
            # E.g. an annex listed in a table of contents with no article body.
            heading = ""
            continue
        if (
            _LOOSE_ARTICLE.match(line)
            and len(line) < 250
            and (line[0].isupper() or not line.endswith((".", ";", ",")))
        ):
            emit()
            heading = line
            paragraphs = []
        elif re.match(r"^(?:hoofdstuk|afdeling|paragraaf)\s+\d", line, re.I):
            emit()
            heading = ""
            paragraphs = []
        elif heading:
            paragraphs.append(line)
    emit()
    return parsed


def parse_local_articles(data: bytes, source: LocalRegulation, as_of: date) -> list[LocalArticle]:
    """Accept only the requested version, never a similarly titled APV from another town."""
    root = _xml(data)
    if root.tag.split("}")[-1] != "cvdr" or _metadata(root, as_of) != source:
        raise CvdrError("De CVDR-versie komt niet overeen met het zoekresultaat.")
    body = root.find("{*}body/{*}regeling/{*}regeling-tekst")
    if body is None:
        raise UnsupportedLayout("De regelingstekst ontbreekt.")
    articles: list[LocalArticle] = []

    def walk(node: ET.Element, path: tuple[str, ...]) -> None:
        tag = node.tag.split("}")[-1]
        heading = _text(node.find("{*}kop"))
        if tag in _SKIPPED or _TITLE_SKIP.search(heading):
            return
        if tag == "artikel":
            parts = [_content(child) for child in node if _tag(child) not in _SKIPPED | {"kop"}]
            body_text = "\n".join(part for part in parts if part)
            if (
                heading
                and body_text
                and not _REPEALED.search(body_text)
                and not re.search(r"\b(?:vervallen|gereserveerd|ingetrokken)\b", heading, re.I)
            ):
                articles.append(LocalArticle(heading, " > ".join(path), body_text))
            return
        next_path = (*path, heading) if heading else path
        for child in node:
            if child.tag.split("}")[-1] != "kop":
                walk(child, next_path)

    try:
        walk(body, ())
        if len(articles) < 10:
            flat = _paragraph_articles(body)
            # Some legacy records put the complete ordinance in the preamble.
            # Only accept a numbered series followed by formal adoption text,
            # when the actual body is empty or contains just a signature.
            if not articles and not flat and len(_content(body)) <= 200:
                preamble = root.find("{*}body/{*}regeling/{*}aanhef")
                if preamble is not None:
                    lines = list(_lines(preamble))
                    adoption = next(
                        (
                            i
                            for i, line in enumerate(lines)
                            if re.match(r"^aldus (?:vastgesteld|besloten)\b", line, re.I)
                        ),
                        None,
                    )
                    if adoption is not None:
                        headings = [
                            m for line in lines[:adoption] if (m := _LOOSE_ARTICLE.match(line))
                        ]
                        if (
                            headings
                            and headings[0][1] in {"1", "1.1", "1:1"}
                            and len({m[1] for m in headings}) >= 10
                        ):
                            flat = _paragraph_articles(preamble)
            if len(flat) >= 10 and len(flat) > len(articles):
                articles = flat
    except RecursionError as exc:
        raise CvdrError("Ongeldige documentstructuur.") from exc
    if not articles:
        raise UnsupportedLayout("Geen bruikbare artikelen.")
    return articles


class CvdrClient:
    """Bounded downloads of public data. No user text or address is sent to SRU."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def _read(self, url: str, params: dict[str, str] | None = None) -> bytes:
        directory = url == _PDOK
        limit = 24_000_000 if directory else _MAX_BYTES
        for attempt in range(3):
            try:
                with self._client.stream(
                    "GET",
                    url,
                    params=params,
                    timeout=25,
                    follow_redirects=False,
                    headers={
                        "Accept": "application/geo+json" if directory else "application/xml",
                        "User-Agent": USER_AGENT,
                    },
                ) as response:
                    response.raise_for_status()
                    data = bytearray()
                    for block in response.iter_bytes(chunk_size=65536):
                        if len(data) + len(block) > limit:
                            raise CvdrError("CVDR-document te groot.")
                        data.extend(block)
                    return bytes(data)
            except httpx.HTTPError as exc:
                if attempt == 2:
                    raise CvdrError("CVDR niet bereikbaar.") from exc
                time.sleep(2**attempt)
        raise AssertionError("unreachable")

    def municipalities(self) -> dict[str, str]:
        """Match present-day CVDR creators to Kadaster codes, ignoring obsolete names.

        Rebuild every request against the configured host. Only the cursor is copied
        from a pagination link, never its URL.
        """
        params = {"f": "json", "limit": "100"}
        names: dict[str, str] = {}
        for _ in range(10):
            try:
                data = json.loads(self._read(_PDOK, params))
                if not isinstance(data, dict) or not data.get("features"):
                    raise CvdrError("Geen gemeentegebieden gevonden.")
                for feature in data["features"]:
                    properties = feature["properties"]
                    code, name = properties["identificatie"], properties["naam"]
                    if (
                        not isinstance(name, str)
                        or not name.strip()
                        or not re.fullmatch(r"GM[0-9]{4}", code)
                        or code in names.values()
                        or name in names
                    ):
                        raise CvdrError("Ongeldige of dubbele gemeentecode.")
                    if code == "GM0164" and name == "Hengelo (O)":
                        name = "Hengelo"
                    names[name] = code
                links = [row["href"] for row in data["links"] if row["rel"] == "next"]
                if not links:
                    return names
                cursor = parse_qs(urlsplit(links[0]).query).get("cursor", [])
                if len(links) != 1 or len(cursor) != 1 or len(cursor[0]) > 256:
                    raise CvdrError("Ongeldige paginering in gemeentelijst.")
                params["cursor"] = cursor[0]
            except (KeyError, TypeError, ValueError, RecursionError) as exc:
                raise CvdrError("Ongeldige gemeentelijst van PDOK.") from exc
        raise CvdrError("Te veel pagina's in gemeentelijst.")

    def discover(self, as_of: date) -> Iterator[LocalRegulation]:
        """Read a national directory using the CVDR validity index and bounded pages."""
        alternatives = " or ".join(f'workid=="{key}"' for key in _OTHER_TITLES)
        query = (
            'organisatieType=="Gemeente" and ((dcterms.title any "plaatselijke APV '
            'politieverordening plaatselijk" or dcterms.alternative any "APV plaatselijke") '
            f'or {alternatives}) and overheidrg.datumGeldendOp="{as_of.isoformat()}" '
            'and (overheidrg.indeling=="verordening" or overheidrg.indeling=="overig")'
        )
        for item in self._records(query, as_of):
            if item.categorie == "algemene verordening":
                yield item

    def discover_subjects(self, as_of: date) -> Iterator[LocalRegulation]:
        """Additional municipal ordinances such as those for events or housing."""
        query = (
            f'organisatieType=="Gemeente" and dcterms.title any "{_SUBJECT_SEARCH}" '
            f'and overheidrg.datumGeldendOp="{as_of.isoformat()}" '
            'and (overheidrg.indeling=="verordening" or overheidrg.indeling=="overig")'
        )
        for item in self._records(query, as_of):
            if item.categorie != "algemene verordening":
                yield item

    def _records(self, query: str, as_of: date) -> Iterator[LocalRegulation]:
        # The index can shift a record to the next page while it is being read.
        # A duplicate then means another record was skipped: read everything again.
        for attempt in range(_ATTEMPTS):
            try:
                candidates = self._candidates(query, as_of)
                break
            except _DuplicateRecord:
                if attempt == _ATTEMPTS - 1:
                    raise
        # Older unclassified records can overlap the current consolidated APV.
        # Use them only when the municipality has no explicitly classified record.
        primary_names = {(reg.gemeente, reg.categorie) for reg, primary in candidates if primary}
        for item, primary in candidates:
            if primary or (item.gemeente, item.categorie) not in primary_names:
                yield item

    def _candidates(self, query: str, as_of: date) -> list[tuple[LocalRegulation, bool]]:
        start = 1
        seen: set[str] = set()
        expected = None
        candidates: list[tuple[LocalRegulation, bool]] = []
        while True:
            page = _xml(
                self._read(
                    SRU_URL,
                    {
                        "operation": "searchRetrieve",
                        "version": "2.0",
                        "x-connection": "CVDR",
                        "query": query,
                        "maximumRecords": str(_PAGE),
                        "startRecord": str(start),
                    },
                )
            )
            total = _text(page.find("{*}numberOfRecords"))
            records = page.findall("{*}records/{*}record/{*}recordData")
            if (
                page.find(".//{*}diagnostic") is not None
                or not re.fullmatch(r"[0-9]{1,4}", total)
                or (expected is not None and expected != int(total))
                or not records
                or len(records) > _PAGE
                or start + len(records) - 1 > int(total)
            ):
                raise CvdrError("Ongeldige of gewijzigde CVDR-pagina.")
            expected = int(total)
            for record in records:
                item = _metadata(record, as_of)
                if item is not None:
                    if item.identifier in seen:
                        raise _DuplicateRecord("Dubbel CVDR-record. Controleer de paginering.")
                    seen.add(item.identifier)
                    primary = _text(record.find(".//{*}indeling")) == "verordening"
                    candidates.append((item, primary))
            start += len(records)
            if start > expected:
                return candidates

    def articles(self, record: LocalRegulation, as_of: date) -> list[LocalArticle]:
        return parse_local_articles(self._read(record.xml_url), record, as_of)
