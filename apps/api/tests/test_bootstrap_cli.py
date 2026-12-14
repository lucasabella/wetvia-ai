"""Batch command composition stays in the application bootstrap."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

import wetvia.bootstrap as bootstrap
from wetvia.config import Settings
from wetvia.llm.adapters.fake import FakeProvider


def test_run_cli_composes_ingest_dependencies_without_constructing_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    embedding_job_factories = []

    class FakeEngine:
        async def dispose(self) -> None:
            events.append("dispose")

    class FakeSource:
        def __enter__(self) -> FakeSource:
            events.append("source-enter")
            return self

        def __exit__(self, *_: object) -> None:
            events.append("source-exit")

    class FakeCli:
        def __call__(self) -> None:
            events.append("cli")

    class FakeEmbedder:
        dimension = 1024
        model_id = "stub/multilingual-e5"

    fake_engine = FakeEngine()
    monkeypatch.setattr(
        bootstrap,
        "create_db_engine",
        lambda database_url: events.append(f"engine:{database_url}") or fake_engine,
    )
    monkeypatch.setattr(
        bootstrap,
        "create_session_factory",
        lambda supplied_engine: events.append("session-factory") or "sessions",
    )
    monkeypatch.setattr(bootstrap, "BwbSRUClient", FakeSource)
    monkeypatch.setattr(
        bootstrap,
        "IngestService",
        lambda sessions, source: events.append("service") or "service",
    )
    monkeypatch.setattr(
        bootstrap,
        "build_cli",
        lambda service, embedding_job_factory: (
            events.append("build-cli")
            or embedding_job_factories.append(embedding_job_factory)
            or FakeCli()
        ),
    )
    monkeypatch.setattr(
        bootstrap,
        "SentenceTransformersEmbedder",
        lambda *args, **kwargs: events.append("model-load") or FakeEmbedder(),
    )

    def reject_llm(_: Settings) -> object:
        raise AssertionError("batch ingestion must not construct an LLM provider")

    monkeypatch.setattr(bootstrap, "get_provider", reject_llm)
    bootstrap.run_cli(Settings(database_url="postgresql+psycopg://test@localhost/wetvia_test"))

    assert events == [
        "engine:postgresql+psycopg://test@localhost/wetvia_test",
        "source-enter",
        "session-factory",
        "service",
        "build-cli",
        "cli",
        "source-exit",
        "dispose",
    ]
    assert len(embedding_job_factories) == 1
    job = embedding_job_factories[0]()
    monkeypatch.setattr(job, "_ensure_model_identity", AsyncMock())
    monkeypatch.setattr(job, "_load_pending", AsyncMock(return_value=[]))
    assert asyncio.run(job.run()).embedded == 0
    assert "model-load" not in events


@pytest.mark.parametrize(
    ("api_key", "expected_modes"),
    [(None, {"local"}), ("not-a-real-key", {"local", "cloud"})],
)
def test_build_app_injects_configured_provider_pipelines_without_loading_embedding_model(
    monkeypatch: pytest.MonkeyPatch,
    api_key: str | None,
    expected_modes: set[str],
) -> None:
    class FakeEngine:
        async def dispose(self) -> None:
            return None

    engine = FakeEngine()
    monkeypatch.setattr(bootstrap, "create_db_engine", lambda _url: engine)
    monkeypatch.setattr(bootstrap, "create_session_factory", lambda _engine: object())
    monkeypatch.setattr(
        bootstrap,
        "get_ollama_provider",
        lambda **_kwargs: FakeProvider([]),
    )
    monkeypatch.setattr(
        bootstrap,
        "OpenAICompatProvider",
        lambda **_kwargs: FakeProvider([]),
    )

    def fail_if_model_loads(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("the embedding model must stay lazy during app construction")

    monkeypatch.setattr(bootstrap, "SentenceTransformersEmbedder", fail_if_model_loads)
    app = bootstrap.build_app(
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://test@localhost/wetvia_test",
            llm_api_key=api_key,
        )
    )

    assert set(app.state.answer_pipelines) == expected_modes
    assert set(app.state.llm_providers) == expected_modes
    assert app.state.retriever is not None
    with pytest.raises(TypeError):
        app.state.answer_pipelines["cloud"] = app.state.answer_pipelines["local"]


def test_eval_reuses_only_the_last_single_query(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    class Adapter:
        def embed(self, texts):
            calls.append(texts)
            return [[1.0] for _ in texts]

    monkeypatch.setattr(bootstrap, "SentenceTransformersEmbedder", lambda *a, **kw: Adapter())
    embedder = bootstrap._LazyEmbedder("test", 1, reuse_query=True)
    embedder.embed(["a"])[0][0] = 0
    assert embedder.embed(["a"]) == [[1.0]]
    embedder.embed(["b"])
    embedder.embed(["a"])
    normal = bootstrap._LazyEmbedder("test", 1)
    normal.embed(["a"])
    normal.embed(["a"])
    assert calls == [["a"], ["b"], ["a"], ["a"], ["a"]]
