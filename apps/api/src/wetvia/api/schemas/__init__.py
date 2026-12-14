"""Public response models."""

from wetvia.api.schemas.chat import (
    ChatAnswerEvent,
    ChatDoneEvent,
    ChatErrorEvent,
    ChatEvent,
    ChatMessageRequest,
    ChatMode,
    ChatRequest,
    ChatRole,
    ChatSourceCard,
    ChatSourcesEvent,
    LocalRequest,
    ServiceRequest,
)
from wetvia.api.schemas.health import ConfiguredChatModes, HealthResponse
from wetvia.api.schemas.online import OnlineRequest, VoorstellenRequest
from wetvia.api.schemas.research import (
    AnalysePaper,
    DossierRequest,
    ModelList,
    PaperLink,
    SearchPapers,
)
from wetvia.api.schemas.search import (
    ScoredChunkResponse,
    SearchResponse,
    SourceDocumentResponse,
    SourceMetadataResponse,
)

__all__ = [
    "AnalysePaper",
    "ChatAnswerEvent",
    "ChatDoneEvent",
    "ChatErrorEvent",
    "ChatEvent",
    "ChatMessageRequest",
    "ChatMode",
    "ChatRequest",
    "ChatRole",
    "ChatSourceCard",
    "ChatSourcesEvent",
    "ConfiguredChatModes",
    "DossierRequest",
    "HealthResponse",
    "LocalRequest",
    "ModelList",
    "OnlineRequest",
    "PaperLink",
    "ScoredChunkResponse",
    "SearchPapers",
    "SearchResponse",
    "ServiceRequest",
    "SourceDocumentResponse",
    "SourceMetadataResponse",
    "VoorstellenRequest",
]
