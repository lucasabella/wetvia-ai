# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2,<3", "scikit-learn>=1.6,<2"]
# ///
"""Fit a small latent semantic index from the selected snapshot, without question labels."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

STOP = [
    "aan",
    "andere",
    "als",
    "bij",
    "binnen",
    "dat",
    "de",
    "deze",
    "die",
    "dit",
    "door",
    "een",
    "en",
    "er",
    "geen",
    "gelet",
    "geldt",
    "hebben",
    "het",
    "hij",
    "hoe",
    "hun",
    "indien",
    "in",
    "is",
    "kan",
    "kunnen",
    "lid",
    "leden",
    "mag",
    "maar",
    "met",
    "mijn",
    "moet",
    "naar",
    "niet",
    "nog",
    "of",
    "om",
    "onder",
    "op",
    "over",
    "per",
    "ten",
    "ter",
    "te",
    "tot",
    "uit",
    "van",
    "voor",
    "waar",
    "wat",
    "welke",
    "wordt",
    "worden",
    "zijn",
    "zich",
    "zij",
    "zo",
    "zou",
    "meer",
    "eerste",
    "tweede",
    "derde",
    "vierde",
    "bedoeld",
    "artikel",
    "artikelen",
    "zoals",
    "dan",
    "reeds",
    "doen",
    "daarbij",
    "wel",
    "door",
    "deze",
    "dat",
    "volgende",
    "worden",
    "zijnde",
    "enige",
    "derde",
    "met",
    "toepassing",
    "heeft",
    "daarvoor",
    "dagen",
]


def packed(matrix: np.ndarray) -> str:
    values = np.rint(normalize(matrix) * 127).clip(-127, 127).astype(np.int8)
    return base64.b64encode(values.tobytes()).decode("ascii")


def build(folder: Path) -> None:
    raw = (folder / "laws.gz").read_bytes()
    laws = json.loads(gzip.decompress(raw))
    texts = [f"{r[2]} {r[2]} {r[7].split(' > ')[-1]} {r[3]}" for r in laws]
    vectorizer = TfidfVectorizer(
        stop_words=sorted(set(STOP)),
        min_df=2,
        max_df=0.4,
        token_pattern=r"(?u)\b[^\W\d_]{3,}\b",
        max_features=20000,
        sublinear_tf=True,
        dtype=np.float32,
    )
    matrix = vectorizer.fit_transform(texts)
    dimensions = 160
    svd = TruncatedSVD(n_components=dimensions, n_iter=6, random_state=42)
    documents = svd.fit_transform(matrix)
    if not np.isfinite(documents).all():
        raise ValueError("Ongeldige matrix.")
    terms = svd.components_.T
    weights = vectorizer.idf_ * np.linalg.norm(terms, axis=1)
    model = {
        "version": 1,
        "size": dimensions,
        "digest": hashlib.sha256(raw).hexdigest(),
        "terms": vectorizer.get_feature_names_out().tolist(),
        "weights": [round(float(w), 6) for w in weights],
        "projection": packed(terms),
        "documents": packed(documents),
    }
    target = folder / "semantic.gz"
    target.write_bytes(
        gzip.compress(json.dumps(model, separators=(",", ":")).encode(), compresslevel=5, mtime=0)
    )
    print(
        "Documenten",
        len(laws),
        "termen",
        len(model["terms"]),
        "dimensies",
        dimensions,
        "bytes",
        target.stat().st_size,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
