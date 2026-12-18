import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import settings

PASSWORD = "secret123"


def _prepare(client: TestClient, email: str = "ws-student@example.com") -> tuple[str, int]:
    registered = client.post(
        "/auth/register", json={"email": email, "password": PASSWORD}
    )
    assert registered.status_code == 201, registered.text

    login = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    created = client.post(
        "/chat/session", headers={"Authorization": f"Bearer {token}"}
    )
    assert created.status_code == 201, created.text
    return token, created.json()["id"]


def _expect_policy_violation(ws) -> None:
    with pytest.raises(WebSocketDisconnect) as exc_info:
        ws.receive_json()
    assert exc_info.value.code == 1008


def test_ws_auth_first_frame_and_message_exchange(ws_client: TestClient) -> None:
    token, session_id = _prepare(ws_client)
    headers = {"Authorization": f"Bearer {token}"}

    with ws_client.websocket_connect(f"/ws/chat?session_id={session_id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        auth_ok = ws.receive_json()
        assert auth_ok["type"] == "auth_ok"
        assert auth_ok["session_id"] == session_id

        ws.send_json({"type": "message", "text": "Когда будет сертификат?"})
        frame = ws.receive_json()
        assert frame["type"] == "message"
        assert frame["user_message"]["sender"] == "user"
        assert frame["user_message"]["text"] == "Когда будет сертификат?"
        assert frame["bot_message"]["sender"] == "bot"
        assert "ертификат" in frame["bot_message"]["text"]

        ws.send_json({"type": "message", "text": "   "})
        error = ws.receive_json()
        assert error["type"] == "error"

        ws.send_json({"type": "message", "text": "Как оплатить курс?"})
        second = ws.receive_json()
        assert second["type"] == "message"
        assert "плат" in second["bot_message"]["text"].lower()

    history = ws_client.get(f"/chat/history/{session_id}", headers=headers)
    assert history.status_code == 200
    messages = history.json()["messages"]
    assert len(messages) == 4
    assert [m["sender"] for m in messages] == ["user", "bot", "user", "bot"]
    assert messages[0]["text"] == "Когда будет сертификат?"
    assert messages[2]["text"] == "Как оплатить курс?"


def test_ws_rejects_invalid_token_with_1008(ws_client: TestClient) -> None:
    _token, session_id = _prepare(ws_client)

    with ws_client.websocket_connect(f"/ws/chat?session_id={session_id}") as ws:
        ws.send_json({"type": "auth", "token": "not-a-real-jwt"})
        error = ws.receive_json()
        assert error["type"] == "auth_error"
        assert error["detail"]
        _expect_policy_violation(ws)

    assert ws_client.post(
        "/auth/login", json={"email": "ws-student@example.com", "password": PASSWORD}
    ).status_code == 200


def test_ws_first_frame_must_be_auth(ws_client: TestClient) -> None:
    token, session_id = _prepare(ws_client)

    with ws_client.websocket_connect(f"/ws/chat?session_id={session_id}") as ws:
        ws.send_json({"type": "message", "text": "Привет"})
        error = ws.receive_json()
        assert error["type"] == "auth_error"
        _expect_policy_violation(ws)


def test_ws_foreign_session_rejected(ws_client: TestClient) -> None:
    _owner_token, owner_session_id = _prepare(ws_client, "ws-owner@example.com")
    stranger_token, _stranger_session_id = _prepare(ws_client, "ws-stranger@example.com")

    with ws_client.websocket_connect(f"/ws/chat?session_id={owner_session_id}") as ws:
        ws.send_json({"type": "auth", "token": stranger_token})
        error = ws.receive_json()
        assert error["type"] == "auth_error"
        _expect_policy_violation(ws)


def test_ws_message_validation(ws_client: TestClient) -> None:
    token, session_id = _prepare(ws_client)
    headers = {"Authorization": f"Bearer {token}"}

    with ws_client.websocket_connect(f"/ws/chat?session_id={session_id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json()["type"] == "auth_ok"

        for bad_text in ("", "   ", " \n\t \n ", "а" * 2001):
            ws.send_json({"type": "message", "text": bad_text})
            assert ws.receive_json()["type"] == "error"

        ws.send_json({"type": "message", "text": "а" * 2000})
        frame = ws.receive_json()
        assert frame["type"] == "message"
        assert len(frame["user_message"]["text"]) == 2000

    history = ws_client.get(f"/chat/history/{session_id}", headers=headers)
    messages = history.json()["messages"]
    assert len(messages) == 2
    assert [m["sender"] for m in messages] == ["user", "bot"]


def test_ws_auth_timeout_closes_with_1008(
    ws_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _token, session_id = _prepare(ws_client)
    monkeypatch.setattr(settings, "ws_auth_timeout", 0.2)

    with ws_client.websocket_connect(f"/ws/chat?session_id={session_id}") as ws:
        error = ws.receive_json()
        assert error["type"] == "auth_error"
        assert "аймаут" in error["detail"]
        _expect_policy_violation(ws)
