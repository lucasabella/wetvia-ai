"""BWB ingestion and embedding job use cases."""

from nl_wetten_ingest import Paper
from wetvia.ingest.embedding import EmbeddingJob, EmbeddingReport
from wetvia.ingest.service import KERN_BWB_IDS, MVP_BWB_IDS, IngestReport, IngestService

__all__ = [
    "KERN_BWB_IDS",
    "MVP_BWB_IDS",
    "EmbeddingJob",
    "EmbeddingReport",
    "IngestReport",
    "IngestService",
    "Paper",
]
