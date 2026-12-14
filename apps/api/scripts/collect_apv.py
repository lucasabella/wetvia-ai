"""Haal gemeentelijke verordeningen op. Er worden geen gebruikersgegevens verstuurd."""

import argparse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from nl_wetten_ingest import CvdrClient
from wetvia.ingest import write_local_archive


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="Doelbestand, bijvoorbeeld apv.zip"
    )
    parser.add_argument(
        "--alleen-apv", action="store_true", help="Sla de aparte themaverordeningen over."
    )
    args = parser.parse_args()
    today = datetime.now(ZoneInfo("Europe/Amsterdam")).date()
    with httpx.Client() as client:
        report = write_local_archive(
            CvdrClient(client), args.output, today, include_subjects=not args.alleen_apv
        )
    print(
        f"{today} · {report.gemeenten} gemeenten · {report.regelingen} regelingen · "
        f"{report.artikelen} artikelen"
    )
    if report.zonder_artikelen:
        print("Alleen een bronlink voor " + ", ".join(report.zonder_artikelen))
    if report.zonder_tekst:
        print("Geen tekst gevonden voor " + ", ".join(report.zonder_tekst))


if __name__ == "__main__":
    main()
