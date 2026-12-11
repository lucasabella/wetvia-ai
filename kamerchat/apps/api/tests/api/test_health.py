"""De healthcheck moet eerlijk zijn over elk onderdeel."""

from __future__ import annotations

from httpx import ASGITransport, AsyncClient

from kamerchat.api.app import create_app
from kamerchat.api.deps import HealthContext
from kamerchat.db.engine import DbStatus


async def test_health_ok(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == {"ok": True, "detail": "ok"}
    assert body["embeddings"]["ok"] is True
    assert body["llm"]["ok"] is True


async def test_health_degraded_zonder_embeddingmodel() -> None:
    async def check_db() -> DbStatus:
        return DbStatus(ok=False, detail="geen actief embeddingmodel in embedding_config")

    app = create_app(
        HealthContext(
            version="0.0.0-test",
            embedding_model="test-model",
            embedding_dimension=1024,
            llm_model="",
            check_db=check_db,
        )
    )
    async with ASGITransport(app=app) as _:
        pass
    from httpx import AsyncClient as Client

    async with Client(transport=ASGITransport(app=app), base_url="http://test") as ac:
        body = (await ac.get("/api/health")).json()
    assert body["status"] == "degraded"
    assert body["database"]["ok"] is False
    assert body["embeddings"]["ok"] is False
    assert body["llm"]["ok"] is False
    assert body["llm"]["detail"] == "geen LLM_MODEL geconfigureerd"
