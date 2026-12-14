"""Opt-in source audit. Uses only the reviewed links, never chat or uploaded data."""

import subprocess
from collections import defaultdict
from urllib.parse import urldefrag

import httpx
from lxml import html

from wetvia.answer import GuidanceRequest, guidance


def normalize(value: str) -> str:
    return " ".join(value.translate({0x2018: "'", 0x2019: "'"}).split())


def main() -> None:
    references: dict[str, dict[str, str]] = defaultdict(dict)
    for route, outcome in (
        ("omgevingsvergunning", "aanvraag"),
        ("dakkapel", "melding"),
        ("dakkapel", "overleg"),
        ("initiatiefwetsvoorstel", "onbekend"),
    ):
        guide = guidance(GuidanceRequest.model_validate({"route": route, "uitkomst": outcome}))
        for step in guide.stappen:
            references[urldefrag(step.bron).url][step.id] = step.citaat
    failed = []
    with httpx.Client(timeout=20, follow_redirects=False) as client:
        for url, quotes in references.items():
            response = client.get(url)
            response.raise_for_status()
            if url.endswith(".pdf"):
                content = subprocess.run(
                    ["pdftotext", "-", "-"],
                    input=response.content,
                    check=True,
                    capture_output=True,
                    timeout=20,
                ).stdout.decode()
            else:
                content = html.fromstring(response.content.decode("utf-8")).text_content()
            text = normalize(content)
            for key, quote in quotes.items():
                if normalize(quote) not in text:
                    failed.append((url, key))
    if failed:
        raise SystemExit(f"Controleer de bron voor {failed}")
    print(
        f"{sum(map(len, references.values()))} stappen gecontroleerd op {len(references)} bronnen."
    )


if __name__ == "__main__":
    main()
