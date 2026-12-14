"""Build an atomic, offline CVDR snapshot from bounded public downloads."""

import hashlib
import json
import time
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from nl_wetten_ingest import CvdrClient, CvdrError, UnsupportedLayout


@dataclass(frozen=True)
class LocalReport:
    gemeenten: int
    regelingen: int
    artikelen: int
    zonder_tekst: tuple[str, ...]
    zonder_artikelen: tuple[str, ...]


def write_local_archive(
    client: CvdrClient,
    output: Path,
    peildatum: date,
    *,
    pause_seconds: float = 0.5,
    include_subjects: bool = True,
) -> LocalReport:
    """Replace the previous file only once all downloaded texts are verified."""
    directory = client.municipalities()
    records = list(client.discover(peildatum))
    if include_subjects:
        records.extend(client.discover_subjects(peildatum))
    regulations = sorted(
        (r for r in records if r.gemeente in directory),
        key=lambda r: (r.gemeente.casefold(), r.identifier),
    )
    if not directory or not regulations:
        raise CvdrError("Geen gemeentelijke bronnen gevonden.")
    if len({r.identifier for r in regulations}) != len(regulations):
        raise CvdrError("De CVDR-selecties overlappen.")
    entries = []
    without_articles = []
    available = set()
    total = 0
    with NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        path = Path(temp.name)
    try:
        with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
            for index, record in enumerate(regulations):
                if index and pause_seconds:
                    time.sleep(pause_seconds)
                try:
                    articles = client.articles(record, peildatum)
                except UnsupportedLayout:
                    articles = []
                if articles:
                    available.add(record.gemeente)
                else:
                    without_articles.append(record.identifier)
                payload = json.dumps(
                    [asdict(article) for article in articles], ensure_ascii=False
                ).encode()
                archive.writestr(record.identifier + ".json", payload)
                entries.append(
                    {
                        **asdict(record),
                        "code": directory[record.gemeente],
                        "artikelen": len(articles),
                        "sha256": hashlib.sha256(payload).hexdigest(),
                    }
                )
                total += len(articles)
            manifest = {
                "schema": 1,
                "peildatum": peildatum,
                "opgehaald_op": datetime.now(UTC),
                "gemeenten": directory,
                "regelingen": entries,
                "herkomst": [
                    "KOOP, Centrale Voorziening Decentrale Regelgeving (CVDR)",
                    "Kadaster via PDOK, Bestuurlijke Gebieden, gemeentegebied",
                ],
            }
            archive.writestr(
                "index.json",
                json.dumps(manifest, ensure_ascii=False, default=lambda d: d.isoformat()),
            )
        if not total:
            raise CvdrError("Geen gemeentelijke artikelen gevonden.")
        path.replace(output)
    finally:
        path.unlink(missing_ok=True)
    missing = tuple(sorted(set(directory).difference(available)))
    return LocalReport(len(directory), len(regulations), total, missing, tuple(without_articles))
