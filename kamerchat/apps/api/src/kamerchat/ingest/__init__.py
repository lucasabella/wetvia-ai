"""Ingest van VLOS-verslagen: parsen en chunken."""

from __future__ import annotations

from kamerchat.ingest.chunk import ChunkDraft, chunk_verslag
from kamerchat.ingest.parse import NS, ParsedVerslag, SpeechUnit, UnitSoort, parse_verslag

__all__ = [
    "NS",
    "ChunkDraft",
    "ParsedVerslag",
    "SpeechUnit",
    "UnitSoort",
    "chunk_verslag",
    "parse_verslag",
]
