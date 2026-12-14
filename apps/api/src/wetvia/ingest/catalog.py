"""Replace an offline catalog only after all pages and municipality codes match."""

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from nl_wetten_ingest import CatalogError, ProductCatalogClient
from wetvia.core import PublicService


@dataclass(frozen=True)
class ServiceReport:
    gelezen: int
    opgenomen: int
    overgeslagen: int
    gemeenten: int
    organisaties: int


def write_service_archive(
    client: ProductCatalogClient, municipalities: dict[str, str], output: Path, as_of: date
) -> ServiceReport:
    """Partition by municipality for fast offline lookups without location sharing."""
    by_code: dict[str, list[PublicService]] = defaultdict(list)
    authorities: Counter[tuple[str, str]] = Counter()
    seen = set()
    skipped = 0
    for page in client.pages(as_of):
        skipped += page.overgeslagen
        for product in page.producten:
            code = "overig"
            if product.soort == "Gemeente":
                code = municipalities.get(product.organisatie, "")
                if not code:
                    skipped += 1
                    continue
            try:
                entry = PublicService(**asdict(product))
            except ValueError:
                skipped += 1
                continue
            key = (product.soort, product.organisatie, product.url)
            if key in seen:
                raise CatalogError("Een loket staat dubbel in de bron. Controleer de paginering.")
            seen.add(key)
            by_code[code].append(entry)
            authorities[key[:2]] += 1
    if not municipalities or not seen:
        raise CatalogError("Geen bruikbare catalogusgegevens.")
    n = len(seen)
    report = ServiceReport(
        n + skipped, n, skipped, len(set(by_code) - {"overig"}), len(authorities)
    )
    hashes = {}
    with NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        path = Path(temp.name)
    try:
        with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
            for code, products in sorted(by_code.items()):
                products.sort(key=lambda p: (p.soort, p.organisatie, p.titel.casefold(), p.url))
                payload = json.dumps(
                    [asdict(p) for p in products], ensure_ascii=False, default=str
                ).encode()
                archive.writestr(f"{code}.json", payload)
                hashes[code] = hashlib.sha256(payload).hexdigest()
            manifest = {
                "schema": 1,
                "peildatum": as_of.isoformat(),
                "opgehaald_op": datetime.now(UTC).isoformat(),
                "gemeenten": municipalities,
                "sha256": hashes,
                "organisaties": [
                    {"soort": kind, "organisatie": name, "aantal": count}
                    for (kind, name), count in sorted(authorities.items())
                ],
                "rapport": asdict(report),
                "herkomst": [
                    "Logius, Samenwerkende Catalogi Producten en Diensten (CC0)",
                    "Kadaster via PDOK, Bestuurlijke Gebieden, gemeentegebied",
                ],
            }
            archive.writestr("index.json", json.dumps(manifest, ensure_ascii=False))
        path.replace(output)
    finally:
        path.unlink(missing_ok=True)
    return report
