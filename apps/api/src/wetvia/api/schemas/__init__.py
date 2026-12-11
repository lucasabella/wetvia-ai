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
)
from wetvia.api.schemas.health import ConfiguredChatModes, HealthResponse
from wetvia.api.schemas.research import (
    AnalysePaper,
    DossierRequest,
    ModelList,
    OnlineRequest,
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
    "ModelList",
    "OnlineRequest",
    "PaperLink",
    "ScoredChunkResponse",
    "SearchPapers",
    "SearchResponse",
    "SourceDocumentResponse",
    "SourceMetadataResponse",
]
