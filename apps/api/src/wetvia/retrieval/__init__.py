"""Public retrieval ports and result types."""

from wetvia.retrieval.hybrid import lexical_query
from wetvia.retrieval.ports import (
    ArticleStatus,
    LegalStatus,
    Retriever,
    ScoredChunk,
    SearchMode,
    SourceDocument,
    SourceMetadata,
)

__all__ = [
    "ArticleStatus",
    "LegalStatus",
    "Retriever",
    "ScoredChunk",
    "SearchMode",
    "SourceDocument",
    "SourceMetadata",
    "lexical_query",
]
