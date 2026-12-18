# ruff: noqa: E402

import asyncio
import os

os.environ.setdefault("LOG_TO_FILE", "false")
os.environ.setdefault("JWT_SECRET", "test-secret-key-with-at-least-32-bytes!")

from collections.abc import AsyncGenerator, Callable, Coroutine, Iterator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.database import Base, get_db
from app.main import app

DEFAULT_PASSWORD = "secret123"


def _make_session_override(
    engine: AsyncEngine,
) -> Callable[[], AsyncGenerator[AsyncSession, None]]:
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    return override_get_db


@pytest_asyncio.fixture
async def db_engine(tmp_path) -> AsyncGenerator[AsyncEngine, None]:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        poolclass=NullPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_engine: AsyncEngine) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_db] = _make_session_override(db_engine)
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def auth_token(client: AsyncClient) -> Callable[..., Coroutine[None, None, str]]:
    async def _make(
        email: str = "student@example.com",
        password: str = DEFAULT_PASSWORD,
    ) -> str:
        register = await client.post(
            "/auth/register", json={"email": email, "password": password}
        )
        assert register.status_code == 201, register.text
        login = await client.post(
            "/auth/login", json={"email": email, "password": password}
        )
        assert login.status_code == 200, login.text
        return login.json()["access_token"]

    return _make


@pytest_asyncio.fixture
async def auth_headers(
    auth_token: Callable[..., Coroutine[None, None, str]],
) -> Callable[..., Coroutine[None, None, dict[str, str]]]:
    async def _make(
        email: str = "student@example.com",
        password: str = DEFAULT_PASSWORD,
    ) -> dict[str, str]:
        token = await auth_token(email=email, password=password)
        return {"Authorization": f"Bearer {token}"}

    return _make


@pytest.fixture
def ws_client(tmp_path) -> Iterator[TestClient]:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'ws_test.db'}",
        poolclass=NullPool,
    )

    async def _create_schema() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create_schema())
    app.dependency_overrides[get_db] = _make_session_override(engine)

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
