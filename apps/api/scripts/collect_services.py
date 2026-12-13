"""Bouw een offline lokettenindex uit Samenwerkende Catalogi en de PDOK-gemeentelijst."""

import argparse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from nl_wetten_ingest import CvdrClient, ProductCatalogClient
from wetvia.ingest import write_service_archive


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Doelbestand, bv. loketten.zip")
    args = parser.parse_args()
    today = datetime.now(ZoneInfo("Europe/Amsterdam")).date()
    with httpx.Client() as client:
        report = write_service_archive(
            ProductCatalogClient(client), CvdrClient(client).municipalities(), args.output, today
        )
    print(
        f"{today} · {report.opgenomen} loketpagina's van {report.organisaties} organisaties, "
        f"waaronder {report.gemeenten} gemeenten · {report.overgeslagen} overgeslagen"
    )


if __name__ == "__main__":
    main()
