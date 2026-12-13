"""Public navigation entries from the government catalog. Never legal evidence."""

import re
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit


def public_service_url(value: str) -> bool:
    """Only direct HTTPS identifiers from the official source may become links.

    No URL is fetched by the application. This validates syntax, not ownership
    or reachability of a particular service.
    """
    if len(value) > 2048 or re.search(r'[\s\x00-\x1f\x7f\\<>"\u202a-\u202e]', value):
        return False
    try:
        split = urlsplit(value)
        return bool(
            split.scheme == "https"
            and split.netloc.lower() == split.hostname
            and re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:nl|frl|eu|org|info|com)",
                split.hostname or "",
            )
        )
    except ValueError:
        return False


@dataclass(frozen=True)
class PublicService:
    organisatie: str
    soort: str
    titel: str
    url: str
    productnamen: tuple[str, ...]
    doelgroepen: tuple[str, ...]
    omschrijving: str
    gewijzigd: date

    def __post_init__(self) -> None:
        if (
            not public_service_url(self.url)
            or not self.titel.strip()
            or len(self.titel) > 500
            or not self.organisatie.strip()
            or not self.soort.strip()
            or len(self.omschrijving) > 600
            or not all(isinstance(s, str) for s in (*self.productnamen, *self.doelgroepen))
            or any("<" in s or ">" in s for s in (self.titel, self.omschrijving))
        ):
            raise ValueError("Ongeldig loket.")
