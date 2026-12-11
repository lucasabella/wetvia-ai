"""Public clients and models for Dutch legal sources."""

from nl_wetten_ingest.bwb import (
    BwbSRUClient,
    SRUDiagnosticError,
    SRUError,
    SRUProtocolError,
    Toestand,
    ToestandDownloadError,
    ToestandStatus,
    changed_since,
    classify,
    search_toestanden,
    select_toestand,
)
from nl_wetten_ingest.dossier import Dossier, DossierEdge, DossierNode, dossier
from nl_wetten_ingest.kamer import KamerClient, Paper, Publication, PublicationError
from nl_wetten_ingest.parse_bwb_xml import (
    BWBXMLParseError,
    Chunk,
    ChunkStatus,
)
from nl_wetten_ingest.parse_bwb_xml import (
    parse as parse_bwb_xml,
)

__all__ = [
    "BWBXMLParseError",
    "BwbSRUClient",
    "Chunk",
    "ChunkStatus",
    "Dossier",
    "DossierEdge",
    "DossierNode",
    "KamerClient",
    "Paper",
    "Publication",
    "PublicationError",
    "SRUDiagnosticError",
    "SRUError",
    "SRUProtocolError",
    "Toestand",
    "ToestandDownloadError",
    "ToestandStatus",
    "changed_since",
    "classify",
    "dossier",
    "parse_bwb_xml",
    "search_toestanden",
    "select_toestand",
]
