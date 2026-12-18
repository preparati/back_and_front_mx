from collections.abc import Callable, Coroutine

from httpx import AsyncClient


async def test_session_and_empty_history(
    client: AsyncClient,
    auth_headers: Callable[..., Coroutine[None, None, dict[str, str]]],
) -> None:
    headers = await auth_headers()

    assert (await client.post("/chat/session")).status_code == 401

    created = await client.post("/chat/session", headers=headers)
    assert created.status_code == 201
    body = created.json()
    assert body["id"] > 0
    assert body["title"]

    history = await client.get(f"/chat/history/{body['id']}", headers=headers)
    assert history.status_code == 200
    assert history.json() == {"session_id": body["id"], "messages": []}


async def test_foreign_session_access_forbidden(
    client: AsyncClient,
    auth_token: Callable[..., Coroutine[None, None, str]],
) -> None:
    owner_token = await auth_token(email="owner@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    stranger_token = await auth_token(email="stranger@example.com")
    stranger_headers = {"Authorization": f"Bearer {stranger_token}"}

    session_id = (await client.post("/chat/session", headers=owner_headers)).json()["id"]

    foreign_history = await client.get(f"/chat/history/{session_id}", headers=stranger_headers)
    assert foreign_history.status_code == 403
    assert foreign_history.json()["code"] == "forbidden"

    missing_history = await client.get("/chat/history/999999", headers=stranger_headers)
    assert missing_history.status_code == 404

    assert (await client.get(f"/chat/history/{session_id}")).status_code == 401

    own_history = await client.get(f"/chat/history/{session_id}", headers=owner_headers)
    assert own_history.status_code == 200
    assert own_history.json()["messages"] == []
