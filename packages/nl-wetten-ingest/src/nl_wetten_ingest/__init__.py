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
from nl_wetten_ingest.catalogus import CatalogError, CatalogPage, Product, ProductCatalogClient
from nl_wetten_ingest.cvdr import (
    CvdrClient,
    CvdrError,
    LocalArticle,
    LocalRegulation,
    UnsupportedLayout,
    parse_local_articles,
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
from nl_wetten_ingest.voorstellen import Voorstel, VoorstellenPagina, voorstellen

__all__ = [
    "BWBXMLParseError",
    "BwbSRUClient",
    "CatalogError",
    "CatalogPage",
    "Chunk",
    "ChunkStatus",
    "CvdrClient",
    "CvdrError",
    "Dossier",
    "DossierEdge",
    "DossierNode",
    "KamerClient",
    "LocalArticle",
    "LocalRegulation",
    "Paper",
    "Product",
    "ProductCatalogClient",
    "Publication",
    "PublicationError",
    "SRUDiagnosticError",
    "SRUError",
    "SRUProtocolError",
    "Toestand",
    "ToestandDownloadError",
    "ToestandStatus",
    "UnsupportedLayout",
    "Voorstel",
    "VoorstellenPagina",
    "changed_since",
    "classify",
    "dossier",
    "parse_bwb_xml",
    "parse_local_articles",
    "search_toestanden",
    "select_toestand",
    "voorstellen",
]
