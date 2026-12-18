from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.models import User
from app.security import verify_password


async def test_register_login_and_me(client: AsyncClient, db_engine: AsyncEngine) -> None:
    response = await client.post(
        "/auth/register",
        json={"email": "Student@Example.com", "password": "secret123"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "student@example.com"
    assert body["id"] > 0
    assert "hashed_password" not in body
    assert "password" not in body

    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "student@example.com"))
        assert user is not None
        assert user.hashed_password != "secret123"
        assert user.hashed_password.startswith("$2")
        assert verify_password("secret123", user.hashed_password)

    duplicate = await client.post(
        "/auth/register",
        json={"email": "student@example.com", "password": "another123"},
    )
    assert duplicate.status_code == 400
    assert duplicate.json()["code"] == "bad_request"

    bad_login = await client.post(
        "/auth/login",
        json={"email": "student@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["code"] == "unauthorized"

    unknown = await client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "secret123"},
    )
    assert unknown.status_code == 401

    login = await client.post(
        "/auth/login",
        json={"email": "student@example.com", "password": "secret123"},
    )
    assert login.status_code == 200
    token_data = login.json()
    assert token_data["token_type"] == "bearer"
    assert token_data["expires_in"] == 3600
    assert token_data["access_token"]

    me = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "student@example.com"

    assert (await client.get("/auth/me")).status_code == 401
    assert (
        await client.get("/auth/me", headers={"Authorization": "Bearer broken.token.value"})
    ).status_code == 401
    assert (
        await client.get("/auth/me", headers={"Authorization": "Bearer "})
    ).status_code == 401


async def test_validation_errors_return_422(client: AsyncClient) -> None:
    bad_email = await client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "secret123"},
    )
    assert bad_email.status_code == 422
    assert bad_email.json()["code"] == "validation_error"

    short_password = await client.post(
        "/auth/register",
        json={"email": "valid@example.com", "password": "12345"},
    )
    assert short_password.status_code == 422

    missing_fields = await client.post("/auth/register", json={})
    assert missing_fields.status_code == 422


async def test_health(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
