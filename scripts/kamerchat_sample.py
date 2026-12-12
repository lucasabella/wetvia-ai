"""Rebuild the small portfolio sample from official Tweede Kamer transcripts."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "kamerchat/apps"
sys.path.insert(0, str(ROOT / "api/src"))
from kamerchat.ingest import parse_verslag  # noqa: E402

reports = [
    (
        "plenair_2023-12-19",
        "67661bde-eba0-4290-b462-c0b0d5d95867",
        [6, 9, 26, 31, 72, 81, 89, 91, 105, 200],
    ),
    ("commissie_2024-01-30", "c4a5ebf4-0bd0-46d3-a887-8b364ffe642a", [1, 2, 3, 4, 5, 6, 12, 13]),
]
records = []
for name, doc_id, indices in reports:
    doc = parse_verslag((ROOT / f"api/tests/fixtures/verslag_{name}.xml").read_bytes())
    for i in indices:
        unit = doc.units[i]
        # Never include the transcript of an interruption in the preceding speech.
        speech = unit.tekst.split("\n", 1)[0]
        label, body = speech.split(": ", 1)
        speaker = re.sub(r"^(Mevrouw |De heer )", "", label.split(" (")[0])
        end = next(
            (m.end() for m in re.finditer(r"[.!?](?= |$)", body) if m.end() > 480), len(body)
        )
        records.append(
            {
                "chunk_id": f"{doc_id}-{i}",
                "tekst": body[:end],
                "metadata": {
                    "vergadering_titel": doc.titel,
                    "datum": str(doc.datum),
                    "vergadering_soort": doc.soort,
                    "publicatiestatus": "Gecorrigeerd",
                    "spreker_naam": speaker,
                    "spreker_fractie": unit.spreker_fractie,
                    "spreker_functie": unit.spreker_functie or "",
                    "tijd_begin": unit.tijd_begin.isoformat(),
                    "agendapunt_titel": unit.agendapunt_titel or "",
                    "agendapunt_onderwerp": "",
                    "bron_url": f"https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/Verslag({doc_id})/resource",
                },
            }
        )
(ROOT / "web/src/lib/api/sample.json").write_text(
    json.dumps(records, indent="\t", ensure_ascii=False) + "\n"
)
