"""Public retrieval ports and result types."""

from wetvia.retrieval.catalog import ServiceArchive, ServiceDirectory, ServiceResult
from wetvia.retrieval.hybrid import lexical_query
from wetvia.retrieval.local import (
    LocalArchive,
    LocalArchiveError,
    LocalDateMismatch,
    LocalDirectory,
    LocalHit,
    LocalResult,
    LocalSource,
    UnknownLocalSource,
    UnknownMunicipality,
    mentioned_municipalities,
)
from wetvia.retrieval.ports import (
    ArticleStatus,
    LegalStatus,
    RegulationCoverage,
    Retriever,
    ScoredChunk,
    SearchMode,
    SourceDocument,
    SourceMetadata,
)

__all__ = [
    "ArticleStatus",
    "LegalStatus",
    "LocalArchive",
    "LocalArchiveError",
    "LocalDateMismatch",
    "LocalDirectory",
    "LocalHit",
    "LocalResult",
    "LocalSource",
    "RegulationCoverage",
    "Retriever",
    "ScoredChunk",
    "SearchMode",
    "ServiceArchive",
    "ServiceDirectory",
    "ServiceResult",
    "SourceDocument",
    "SourceMetadata",
    "UnknownLocalSource",
    "UnknownMunicipality",
    "lexical_query",
    "mentioned_municipalities",
]
