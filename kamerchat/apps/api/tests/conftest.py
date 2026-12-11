"""Gedeelde fixtures."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from kamerchat.api.app import create_app
from kamerchat.api.deps import HealthContext
from kamerchat.db.engine import DbStatus


def _db_url() -> str | None:
    return os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")


@pytest.fixture(scope="session")
def database_url() -> str:
    """URL van een wegwerp-database; sla DB-tests over als die er niet is."""
    url = _db_url()
    if not url:
        pytest.skip("geen TEST_DATABASE_URL/DATABASE_URL; DB-tests overgeslagen")
    return url


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Client tegen de app met een altijd-gezonde context."""

    async def check_db() -> DbStatus:
        return DbStatus(ok=True, detail="ok", embedding_dimension=1024, active_model="test-model")

    app = create_app(
        HealthContext(
            version="0.0.0-test",
            embedding_model="test-model",
            embedding_dimension=1024,
            llm_model="test-llm",
            check_db=check_db,
        )
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
