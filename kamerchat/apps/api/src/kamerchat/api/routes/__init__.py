"""Routers van de API."""

from kamerchat.api.routes.chat import router as chat_router
from kamerchat.api.routes.feedback import router as feedback_router
from kamerchat.api.routes.health import router as health_router
from kamerchat.api.routes.search import router as search_router
from kamerchat.api.routes.sources import router as sources_router
from kamerchat.api.routes.sprekers import router as sprekers_router
from kamerchat.api.routes.stats import router as stats_router

__all__ = [
    "chat_router",
    "feedback_router",
    "health_router",
    "search_router",
    "sources_router",
    "sprekers_router",
    "stats_router",
]
