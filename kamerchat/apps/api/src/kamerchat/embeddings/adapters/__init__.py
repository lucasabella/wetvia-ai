"""Embedding-adapters."""

from kamerchat.embeddings.adapters.factory import build_embedder
from kamerchat.embeddings.adapters.fake import FakeEmbedder
from kamerchat.embeddings.adapters.http import HttpEmbedder
from kamerchat.embeddings.adapters.local import LocalEmbedder

__all__ = ["FakeEmbedder", "HttpEmbedder", "LocalEmbedder", "build_embedder"]
