"""HTTP-client voor de Tweede Kamer Open Data API (OData v4, API-versie 2.0).

Twee soorten request: de lijst ``/Verslag`` (metadata, gepagineerd) en
``/Verslag(<id>)/resource`` (de XML-bytes). Alle queryparameters gaan via
``httpx``, zodat ``$``, spaties en quotes correct gepercent-encodeerd worden.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Mapping
from datetime import UTC, date, datetime
from types import TracebackType
from typing import Any
from uuid import UUID

import httpx

from kamerchat.tk.models import VerslagMeta

#: Velden die we van ``Verslag`` nodig hebben. ``Datum`` bestaat hier niet.
VERSLAG_SELECT: str = "Id,Soort,Status,ContentType,ContentLength,Vergadering_Id,ApiGewijzigdOp"

#: De vergadering meeliften; ``Verslag`` heeft zelf geen datum.
VERGADERING_EXPAND: str = "Vergadering($select=Datum,Soort,Titel,Vergaderjaar)"

#: Harde grens van de API: ``$top`` boven 250 geeft HTTP 400.
MAX_TOP: int = 250

#: Aantal pogingen per request, inclusief de eerste.
MAX_POGINGEN: int = 3

#: Wachttijd van de eerste herkansing; daarna exponentieel.
WACHTTIJD_BASIS: float = 0.5


class TkApiError(RuntimeError):
    """Fout van de TK-API: status (als die er is) plus een stuk van de body."""

    def __init__(self, melding: str, *, status: int | None = None) -> None:
        super().__init__(melding)
        self.status = status


async def _sleep(seconden: float) -> None:
    """Wacht tussen twee pogingen. Tests vervangen deze functie."""
    await asyncio.sleep(seconden)


class TkClient:
    """Client voor de ``Verslag``-entiteit van het Tweede Kamer Gegevensmagazijn.

    Gebruik hem als async context manager::

        async with TkClient("https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0") as tk:
            async for meta in tk.iter_verslagen(vergaderjaar="2025-2026"):
                ...
    """

    def __init__(
        self,
        base_url: str,
        *,
        page_size: int = 250,
        timeout: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not 1 <= page_size <= MAX_TOP:
            raise ValueError(f"page_size moet tussen 1 en {MAX_TOP} liggen, niet {page_size}")
        if timeout <= 0:
            raise ValueError(f"timeout moet positief zijn, niet {timeout}")
        self._base_url = base_url.rstrip("/")
        self._page_size = page_size
        self._timeout = timeout
        self._transport = transport
        self._http: httpx.AsyncClient | None = None

    async def __aenter__(self) -> TkClient:
        self._http = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
            transport=self._transport,
            headers={"Accept": "application/json"},
        )
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        """Sluit de onderliggende HTTP-verbindingen."""
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    @property
    def page_size(self) -> int:
        """Aantal records per pagina."""
        return self._page_size

    @property
    def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            raise RuntimeError("TkClient is niet gestart; gebruik 'async with TkClient(...)'.")
        return self._http

    # ------------------------------------------------------------------ lezen

    async def list_verslagen(
        self,
        *,
        skip: int = 0,
        gewijzigd_sinds: datetime | None = None,
        vergaderjaar: str | None = None,
    ) -> list[VerslagMeta]:
        """Haal één pagina verslagmetadata op, gesorteerd op ``ApiGewijzigdOp``."""
        if skip < 0:
            raise ValueError(f"skip mag niet negatief zijn, niet {skip}")
        params = {
            "$top": str(self._page_size),
            "$skip": str(skip),
            "$select": VERSLAG_SELECT,
            "$expand": VERGADERING_EXPAND,
            "$filter": self._filter(gewijzigd_sinds, vergaderjaar),
            "$orderby": "ApiGewijzigdOp asc",
        }
        response = await self._get("Verslag", params=params)
        return [self._naar_meta(item) for item in self._waarden(response)]

    async def iter_verslagen(
        self,
        *,
        gewijzigd_sinds: datetime | None = None,
        vergaderjaar: str | None = None,
        max_items: int | None = None,
    ) -> AsyncIterator[VerslagMeta]:
        """Pagineer door ``Verslag`` tot een pagina leeg is of ``max_items`` bereikt is."""
        if max_items is not None and max_items < 0:
            raise ValueError(f"max_items mag niet negatief zijn, niet {max_items}")
        skip = 0
        geleverd = 0
        while True:
            if max_items is not None and geleverd >= max_items:
                return
            pagina = await self.list_verslagen(
                skip=skip,
                gewijzigd_sinds=gewijzigd_sinds,
                vergaderjaar=vergaderjaar,
            )
            if not pagina:
                return
            for meta in pagina:
                if max_items is not None and geleverd >= max_items:
                    return
                yield meta
                geleverd += 1
            # Niet blind page_size optellen: de API mag minder terugsturen.
            skip += len(pagina)

    async def get_verslag(self, verslag_id: UUID) -> VerslagMeta | None:
        """Haal de metadata van één verslag op; ``None`` als het niet bestaat."""
        try:
            response = await self._get(
                f"Verslag({verslag_id})",
                params={"$expand": VERGADERING_EXPAND},
            )
        except TkApiError as fout:
            if fout.status == 404:
                return None
            raise
        return self._naar_meta(self._object(response))

    async def download_verslag(self, verslag_id: UUID) -> bytes:
        """Haal de XML-bytes van één verslag op (UTF-8 met BOM)."""
        response = await self._get(f"Verslag({verslag_id})/resource")
        return response.content

    def resource_url(self, verslag_id: UUID) -> str:
        """Volledige URL van de XML-bytes, bijvoorbeeld voor ``vergadering.bron_url``."""
        return f"{self._base_url}/Verslag({verslag_id})/resource"

    # ------------------------------------------------------------------ intern

    @staticmethod
    def _filter(gewijzigd_sinds: datetime | None, vergaderjaar: str | None) -> str:
        """Bouw het ``$filter``-expressie; ``Verslag`` heeft zelf geen vergaderjaar."""
        delen = ["Verwijderd eq false"]
        if gewijzigd_sinds is not None:
            moment = gewijzigd_sinds
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=UTC)
            delen.append(
                f"ApiGewijzigdOp gt {moment.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}"
            )
        if vergaderjaar:
            if "'" in vergaderjaar:
                raise ValueError(f"vergaderjaar mag geen quote bevatten: {vergaderjaar!r}")
            # Vergaderjaar zit op de genavigeerde Vergadering, niet op Verslag.
            delen.append(f"Vergadering/Vergaderjaar eq '{vergaderjaar}'")
        return " and ".join(delen)

    async def _get(self, url: str, *, params: Mapping[str, str] | None = None) -> httpx.Response:
        """GET met retry op 429, 5xx en transportfouten; andere 4xx meteen fataal."""
        melding = ""
        status: int | None = None
        for poging in range(1, MAX_POGINGEN + 1):
            try:
                response = await self._client.get(url, params=params)
            except httpx.TransportError as fout:
                melding = f"TK-API niet bereikbaar: {type(fout).__name__}: {fout}"
                status = None
            else:
                if response.status_code < 400:
                    return response
                melding = self._foutmelding(response)
                status = response.status_code
                if response.status_code != 429 and response.status_code < 500:
                    raise TkApiError(melding, status=status)
            if poging < MAX_POGINGEN:
                await _sleep(WACHTTIJD_BASIS * 2 ** (poging - 1))
        raise TkApiError(f"{melding} (na {MAX_POGINGEN} pogingen)", status=status)

    @staticmethod
    def _foutmelding(response: httpx.Response) -> str:
        body = response.content.decode("utf-8", "replace")
        stuk = " ".join(body.split())[:300]
        if not stuk:
            return (
                f"TK-API gaf HTTP {response.status_code} voor {response.request.url} "
                "(lege response)"
            )
        return f"TK-API gaf HTTP {response.status_code} voor {response.request.url}: {stuk}"

    @staticmethod
    def _json(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError as fout:
            raise TkApiError(f"TK-API gaf geen geldige JSON voor {response.request.url}") from fout

    def _object(self, response: httpx.Response) -> dict[str, Any]:
        body = self._json(response)
        if not isinstance(body, dict):
            raise TkApiError(f"TK-API gaf geen JSON-object voor {response.request.url}")
        return body

    def _waarden(self, response: httpx.Response) -> list[dict[str, Any]]:
        body = self._object(response)
        waarden = body.get("value")
        if not isinstance(waarden, list):
            raise TkApiError(f"TK-API antwoord zonder 'value'-lijst voor {response.request.url}")
        return [item for item in waarden if isinstance(item, dict)]

    @staticmethod
    def _naar_meta(item: dict[str, Any]) -> VerslagMeta:
        """Vertaal één OData-record naar :class:`VerslagMeta`."""
        vergadering = item.get("Vergadering")
        uitbreiding = vergadering if isinstance(vergadering, dict) else {}
        return VerslagMeta(
            id=_uuid_verplicht(item.get("Id"), "Id"),
            vergadering_id=_uuid_verplicht(item.get("Vergadering_Id"), "Vergadering_Id"),
            publicatiestatus=_tekst(item.get("Status")) or "",
            publicatie_soort=_tekst(item.get("Soort")) or "",
            content_type=_tekst(item.get("ContentType")) or "",
            content_length=_geheel_getal(item.get("ContentLength")),
            api_gewijzigd_op=_datumtijd_verplicht(item.get("ApiGewijzigdOp"), "ApiGewijzigdOp"),
            datum=_datum(uitbreiding.get("Datum")),
            vergadering_soort=_tekst(uitbreiding.get("Soort")),
            titel=_tekst(uitbreiding.get("Titel")),
            vergaderjaar=_tekst(uitbreiding.get("Vergaderjaar")),
        )


def _tekst(waarde: object) -> str | None:
    """Strippen en leeg naar ``None``."""
    if waarde is None:
        return None
    tekst = str(waarde).strip()
    return tekst or None


def _uuid_verplicht(waarde: object, veld: str) -> UUID:
    if waarde is None:
        raise TkApiError(f"TK-API-record mist het verplichte veld {veld}")
    try:
        return UUID(str(waarde))
    except ValueError as fout:
        raise TkApiError(f"TK-API-record heeft een ongeldige {veld}: {waarde!r}") from fout


def _geheel_getal(waarde: object) -> int:
    if waarde is None:
        return 0
    if isinstance(waarde, bool):
        raise TkApiError(f"TK-API-record heeft een ongeldige ContentLength: {waarde!r}")
    if isinstance(waarde, int):
        return waarde
    try:
        return int(str(waarde))
    except ValueError as fout:
        raise TkApiError(f"TK-API-record heeft een ongeldige ContentLength: {waarde!r}") from fout


def _datumtijd_verplicht(waarde: object, veld: str) -> datetime:
    if waarde is None:
        raise TkApiError(f"TK-API-record mist het verplichte veld {veld}")
    try:
        return datetime.fromisoformat(str(waarde))
    except ValueError as fout:
        raise TkApiError(f"TK-API-record heeft een ongeldige {veld}: {waarde!r}") from fout


def _datum(waarde: object) -> date | None:
    """Datum uit een OData-datetime; ``None`` als hij ontbreekt of onleesbaar is."""
    if waarde is None:
        return None
    try:
        return datetime.fromisoformat(str(waarde)).date()
    except ValueError:
        return None


__all__ = [
    "MAX_TOP",
    "VERGADERING_EXPAND",
    "VERSLAG_SELECT",
    "TkApiError",
    "TkClient",
]
