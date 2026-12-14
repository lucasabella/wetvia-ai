"""Composition root. This is the only module that constructs ``Settings``."""

import asyncio
import ipaddress
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from threading import Lock
from types import MappingProxyType
from urllib.parse import urlsplit

from fastapi import FastAPI

from nl_wetten_ingest import BwbSRUClient, KamerClient
from wetvia.answer import AnswerPipeline, ResearchPipeline, Utf8ByteUpperBoundCounter
from wetvia.api import create_app
from wetvia.api.deps import HealthContext
from wetvia.api.schemas.chat import ChatMode
from wetvia.cli import build_cli
from wetvia.config import Settings
from wetvia.db import create_db_engine, create_session_factory, database_status
from wetvia.db.engine import DbStatus
from wetvia.embeddings.adapters.sentence_transformers import SentenceTransformersEmbedder
from wetvia.ingest import EmbeddingJob, IngestService
from wetvia.llm.adapters.catalog import ModelCatalog
from wetvia.llm.adapters.ollama import OllamaProvider
from wetvia.llm.adapters.openai_compat import OpenAICompatProvider
from wetvia.llm.ports import LLMProvider
from wetvia.retrieval import LocalArchive, ServiceArchive
from wetvia.retrieval.adapters.pg import PgHybridRetriever
from wetvia.retrieval.ports import Retriever

SCALEWAY_API_BASE_URL = "https://api.scaleway.ai/v1"
MISTRAL_API_BASE_URL = "https://api.mistral.ai/v1"

# Cloud mode is disclosed to users as EU processing, so only pinned EU endpoints
# are accepted. An OpenAI-compatible URL alone does not establish EU residency.
EU_CLOUD_PROCESSORS = {
    "api.scaleway.ai": (SCALEWAY_API_BASE_URL, "Scaleway (Parijs)"),
    "api.mistral.ai": (MISTRAL_API_BASE_URL, "Mistral AI (Parijs)"),
}


@dataclass(frozen=True, slots=True)
class RetrieverRuntime:
    """Public retrieval composition and embedding-space identity for consumers."""

    retriever: Retriever
    model_id: str
    dimension: int


class _LazyEmbedder:
    """Defer sentence-transformers and its model files until the first search."""

    def __init__(self, model_id: str, dimension: int, *, reuse_query: bool = False) -> None:
        self._reuse_query = reuse_query
        self._last: tuple[str, list[float]] | None = None
        self.model_id = model_id
        self.dimension = dimension
        self._adapter: SentenceTransformersEmbedder | None = None
        self._lock = Lock()

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        adapter = self._get_adapter()
        if not self._reuse_query or len(texts) != 1:
            return adapter.embed(texts)
        # Evaluation runs vector and hybrid search consecutively for each question.
        previous = self._last
        if previous is not None and previous[0] == texts[0]:
            return [previous[1].copy()]
        vectors = adapter.embed(texts)
        self._last = (texts[0], vectors[0].copy())
        return vectors

    def _get_adapter(self) -> SentenceTransformersEmbedder:
        if self._adapter is None:
            with self._lock:
                if self._adapter is None:
                    self._adapter = SentenceTransformersEmbedder(
                        self.model_id,
                        dimension=self.dimension,
                    )
        return self._adapter


def package_version() -> str:
    try:
        return version("wetvia-api")
    except PackageNotFoundError:
        return "0.0.0"


def get_provider(settings: Settings) -> LLMProvider:
    """Build one explicitly selected adapter for legacy consumers and tests."""
    if settings.llm_provider == "ollama":
        if not _is_trusted_local_endpoint(settings.llm_base_url) or not settings.llm_model.strip():
            raise RuntimeError("local LLM must use a trusted same-machine URL and model")
        return get_ollama_provider(base_url=settings.llm_base_url, model=settings.llm_model)
    if settings.llm_api_key is None or not settings.llm_api_key.get_secret_value().strip():
        raise RuntimeError("LLM_API_KEY is required when LLM_PROVIDER is openai_compat")
    processor = eu_cloud_processor(settings.cloud_llm_base_url)
    if processor is None or not settings.cloud_llm_model.strip():
        raise RuntimeError("cloud mode requires a pinned EU endpoint (Scaleway or Mistral)")
    api_key = settings.llm_api_key.get_secret_value()
    return OpenAICompatProvider(
        base_url=processor[0],
        model=settings.cloud_llm_model,
        api_key=api_key,
    )


def get_chat_providers(settings: Settings) -> dict[ChatMode, LLMProvider]:
    """Build the configured local/cloud adapters for per-request selection."""
    providers: dict[ChatMode, LLMProvider] = {}
    if _is_trusted_local_endpoint(settings.llm_base_url) and settings.llm_model.strip():
        providers["local"] = get_ollama_provider(
            base_url=settings.llm_base_url,
            model=settings.llm_model,
        )
    cloud_key = (
        settings.llm_api_key.get_secret_value().strip() if settings.llm_api_key is not None else ""
    )
    processor = eu_cloud_processor(settings.cloud_llm_base_url)
    if cloud_key and processor is not None and settings.cloud_llm_model.strip():
        providers["cloud"] = OpenAICompatProvider(
            base_url=processor[0],
            model=settings.cloud_llm_model,
            api_key=cloud_key,
        )
    return providers


def _is_trusted_local_endpoint(value: str) -> bool:
    """Accept only loopback Ollama endpoints and our Docker-to-host alias.

    The selected mode is disclosed to users as local, so an arbitrary Ollama
    compatible URL must never inherit that label. Docker Compose explicitly
    maps ``host.docker.internal`` to the host gateway and offers ``ollama`` as
    a service alias in its GPU profile.
    """
    try:
        parsed = urlsplit(value.strip())
        port = parsed.port
        hostname = parsed.hostname
    except ValueError:
        return False
    if (
        parsed.scheme not in {"http", "https"}
        or hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        return False
    if port is not None and not 1 <= port <= 65535:
        return False
    normalized_host = hostname.rstrip(".").lower()
    if normalized_host in {"host.docker.internal", "ollama"}:
        return True
    try:
        return ipaddress.ip_address(normalized_host).is_loopback
    except ValueError:
        return normalized_host == "localhost"


def eu_cloud_processor(value: str) -> tuple[str, str] | None:
    """Return the pinned base URL and display name for an allowed EU endpoint."""
    try:
        parsed = urlsplit(value.strip())
        port = parsed.port
    except ValueError:
        return None
    processor = EU_CLOUD_PROCESSORS.get(parsed.hostname or "")
    if (
        processor is None
        or parsed.scheme != "https"
        or parsed.path.rstrip("/") != "/v1"
        or port not in {None, 443}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        return None
    return processor


def get_ollama_provider(
    *,
    base_url: str,
    model: str,
    num_ctx: int | None = None,
    keep_alive: int | str | None = None,
    think: bool | None = None,
) -> LLMProvider:
    """Build an explicitly configured local provider for tools such as eval."""
    return OllamaProvider(
        base_url=base_url,
        model=model,
        num_ctx=num_ctx,
        keep_alive=keep_alive,
        think=think,
    )


@asynccontextmanager
async def open_retriever(settings: Settings | None = None) -> AsyncIterator[RetrieverRuntime]:
    """Compose a date-aware retriever and dispose its database engine on exit.

    Evaluation and other in-process consumers use this public composition API
    instead of importing the PostgreSQL adapter or reading settings directly.
    """
    loaded = settings if settings is not None else Settings()
    engine = create_db_engine(loaded.database_url)
    try:
        sessions = create_session_factory(engine)
        yield RetrieverRuntime(
            retriever=PgHybridRetriever(
                sessions,
                _LazyEmbedder(loaded.embedding_model, loaded.embedding_dimension, reuse_query=True),
            ),
            model_id=loaded.embedding_model,
            dimension=loaded.embedding_dimension,
        )
    finally:
        await engine.dispose()


def build_app(settings: Settings | None = None) -> FastAPI:
    loaded = settings if settings is not None else Settings()
    engine = create_db_engine(loaded.database_url)

    async def check_db() -> DbStatus:
        return await database_status(engine)

    async def shutdown() -> None:
        await engine.dispose()

    lightweight = loaded.wetvia_lightweight
    providers = {} if lightweight else get_chat_providers(loaded)
    context = HealthContext(
        version=package_version(),
        check_db=check_db,
        local_configured=lightweight or "local" in providers,
        cloud_configured="cloud" in providers,
        cloud_processor=(
            processor[1]
            if "cloud" in providers
            and (processor := eu_cloud_processor(loaded.cloud_llm_base_url)) is not None
            else None
        ),
    )
    sessions = create_session_factory(engine)
    retriever = PgHybridRetriever(
        sessions,
        _LazyEmbedder(loaded.embedding_model, loaded.embedding_dimension),
    )
    answer_pipelines = {
        mode: AnswerPipeline(
            retriever,
            provider,
            token_counter=Utf8ByteUpperBoundCounter(),
            abstention_tau=loaded.answer_abstention_tau,
            require_quotes=True,
        )
        for mode, provider in providers.items()
    }
    if lightweight:
        answer_pipelines["local"] = AnswerPipeline(retriever, None)
    catalogs: dict[ChatMode, ModelCatalog] = {}
    if "local" in providers:
        catalogs["local"] = ModelCatalog(loaded.llm_base_url, loaded.llm_model)
    cloud = eu_cloud_processor(loaded.cloud_llm_base_url)
    if "cloud" in providers and loaded.llm_api_key and cloud:
        catalogs["cloud"] = ModelCatalog(
            cloud[0], loaded.cloud_llm_model, loaded.llm_api_key.get_secret_value().strip()
        )
    app = create_app(
        catalogs=catalogs,
        keyword_only=lightweight,
        kamer=KamerClient() if loaded.kamer_online else None,
        local_archive=LocalArchive(loaded.apv_archive) if loaded.apv_archive else None,
        service_archive=ServiceArchive(loaded.service_archive) if loaded.service_archive else None,
        research_pipelines={
            mode: ResearchPipeline(retriever, provider, loaded.answer_abstention_tau)
            for mode, provider in providers.items()
        },
        context=context,
        retriever=retriever,
        answer_pipelines=answer_pipelines,
        shutdown=shutdown,
    )
    app.state.session_factory = sessions
    app.state.llm_providers = MappingProxyType(dict(providers))
    return app


def run_cli(settings: Settings | None = None) -> None:
    """Compose the batch CLI without constructing API or LLM adapters."""
    loaded = settings if settings is not None else Settings()
    engine = create_db_engine(loaded.database_url)
    try:
        with BwbSRUClient() as source:
            session_factory = create_session_factory(engine)

            def create_embedding_job() -> EmbeddingJob:
                embedder = _LazyEmbedder(
                    loaded.embedding_model,
                    dimension=loaded.embedding_dimension,
                )
                return EmbeddingJob(
                    session_factory,
                    embedder,
                    batch_size=loaded.embedding_batch_size,
                )

            service = IngestService(session_factory, source)
            build_cli(service, create_embedding_job)()
    finally:
        asyncio.run(engine.dispose())


_app: FastAPI | None = None


def __getattr__(name: str) -> FastAPI:
    global _app
    if name == "app":
        if _app is None:
            _app = build_app()
        return _app
    message = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(message)
