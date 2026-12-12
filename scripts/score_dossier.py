# /// script
# requires-python = ">=3.12"
# dependencies = ["onnxruntime==1.32.0", "tokenizers==0.23.3", "numpy>=2,<3"]
# ///
"""Freeze cosine similarities for the browser experiment. Never ship model files."""

import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

DATA = Path(__file__).resolve().parents[1] / "apps/web/src/lib/dossier"
MODEL = "Xenova/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
CACHE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / ".cache/wetvia" / REVISION


def fetch(file: str, digest: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / Path(file).name
    if not target.exists():
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{file}"
        with urllib.request.urlopen(url, timeout=120) as response, target.open("wb") as out:
            shutil.copyfileobj(response, out)
    with target.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Unexpected checksum for {target}")
    return target


model = fetch(
    "onnx/model_quantized.onnx", "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc"
)
tokenizer = Tokenizer.from_file(
    str(fetch("tokenizer.json", "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441"))
)
tokenizer.enable_truncation(max_length=128)
session = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])


def embed(text: str) -> np.ndarray:
    encoded = tokenizer.encode(text)
    fields = {
        "input_ids": encoded.ids,
        "attention_mask": encoded.attention_mask,
        "token_type_ids": encoded.type_ids,
    }
    inputs = {i.name: np.array([fields[i.name]], dtype=np.int64) for i in session.get_inputs()}
    hidden = session.run(None, inputs)[0][0]
    vector = np.average(hidden, axis=0, weights=encoded.attention_mask)
    return vector / np.linalg.norm(vector)


docs = json.loads((DATA / "publications.json").read_text())
texts = {
    key: p["ref"] + " " + p["text"] for doc in docs.values() for key, p in doc["passages"].items()
}
vectors = np.stack([embed(text) for text in texts.values()])
cases = json.loads((DATA / "cases.json").read_text())
scores = {q: (vectors @ embed(q)).round(6).tolist() for q, _ in cases}
fingerprint = hashlib.sha256(
    json.dumps([texts, cases], ensure_ascii=False, separators=(",", ":")).encode()
).hexdigest()
result = {
    "sha256": fingerprint,
    "model": MODEL,
    "revision": REVISION,
    "ids": list(texts),
    "scores": scores,
}
(DATA / "cosine.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
