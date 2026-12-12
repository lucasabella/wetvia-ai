"""Recheck each displayed excerpt against its publication (network required)."""

import html
import json
import re
import urllib.request
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "apps/web/src/lib/dossier/publications.json"
for doc in json.loads(path.read_text()).values():
    with urllib.request.urlopen(doc["url"], timeout=30) as response:
        raw = response.read().decode("utf-8")
    page = " ".join(html.unescape(re.sub("<[^>]*>", " ", raw)).split())
    for key, passage in doc["passages"].items():
        if passage["text"] not in page:
            raise ValueError(f"{key} missing in {doc['url']}")
    print(doc["label"], len(doc["passages"]), "passages matched")
