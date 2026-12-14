"""BWB ingestion and embedding job use cases."""

from nl_wetten_ingest import Dossier, DossierEdge, Paper
from wetvia.ingest.catalog import ServiceReport, write_service_archive
from wetvia.ingest.embedding import EmbeddingJob, EmbeddingReport
from wetvia.ingest.local import LocalReport, write_local_archive
from wetvia.ingest.service import (
    BESTUUR_BWB_IDS,
    KERN_BWB_IDS,
    MVP_BWB_IDS,
    IngestReport,
    IngestService,
)

__all__ = [
    "BESTUUR_BWB_IDS",
    "KERN_BWB_IDS",
    "MVP_BWB_IDS",
    "Dossier",
    "DossierEdge",
    "EmbeddingJob",
    "EmbeddingReport",
    "IngestReport",
    "IngestService",
    "LocalReport",
    "Paper",
    "ServiceReport",
    "write_local_archive",
    "write_service_archive",
]
