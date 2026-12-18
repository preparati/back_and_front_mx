import asyncio
import json
import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.websockets import WebSocketState

from app.config import settings
from app.database import get_db
from app.exceptions import AppError
from app.models import User
from app.schemas import MAX_MESSAGE_LENGTH, MessageOut
from app.security import decode_access_token
from app.services import get_owned_session, save_exchange

logger = logging.getLogger("app")
router = APIRouter(tags=["WebSocket"])


async def _reject(websocket: WebSocket, session_id: int, detail: str) -> None:
    logger.warning(f"WS auth error: session_id={session_id}, {detail}")
    await websocket.send_json({"type": "auth_error", "detail": detail})
    await websocket.close(code=1008, reason="authentication failed")


async def _error(websocket: WebSocket, session_id: int, detail: str) -> None:
    logger.warning(f"WS message error: session_id={session_id}, {detail}")
    await websocket.send_json({"type": "error", "detail": detail})


@router.websocket("/ws/chat")
async def chat_websocket(
    websocket: WebSocket,
    session_id: int,
    db: AsyncSession = Depends(get_db),
) -> None:
    await websocket.accept()

    try:
        frame = await asyncio.wait_for(websocket.receive(), timeout=settings.ws_auth_timeout)
    except TimeoutError:
        await _reject(websocket, session_id, "Таймаут аутентификации: отправьте auth-фрейм")
        return
    except WebSocketDisconnect:
        return

    if frame.get("type") == "websocket.disconnect":
        return

    raw = frame.get("text")
    if not raw:
        await _reject(websocket, session_id, "Ожидается JSON-фрейм авторизации")
        return

    try:
        auth = json.loads(raw)
    except json.JSONDecodeError:
        await _reject(websocket, session_id, "Некорректный JSON в auth-фрейме")
        return

    if not isinstance(auth, dict) or auth.get("type") != "auth":
        await _reject(websocket, session_id, "Первый фрейм должен иметь type=auth")
        return

    token = auth.get("token")
    if not isinstance(token, str) or not token:
        await _reject(websocket, session_id, "В auth-фрейме отсутствует token")
        return

    try:
        user_id = decode_access_token(token)
    except AppError as exc:
        await _reject(websocket, session_id, exc.message)
        return

    user = await db.get(User, user_id)
    if user is None:
        await _reject(websocket, session_id, "Пользователь не найден")
        return

    try:
        session = await get_owned_session(db, session_id, user.id)
    except AppError as exc:
        await _reject(websocket, session_id, exc.message)
        return

    logger.info(f"WS auth ok: user_id={user.id}, session_id={session.id}")
    await websocket.send_json({"type": "auth_ok", "session_id": session.id, "user_id": user.id})

    while True:
        try:
            message = await websocket.receive()
        except WebSocketDisconnect:
            break

        if message.get("type") == "websocket.disconnect":
            break

        raw = message.get("text")
        if not raw:
            continue

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            await _error(websocket, session.id, "Некорректный JSON")
            continue

        if not isinstance(data, dict) or data.get("type") != "message":
            await _error(websocket, session.id, "Ожидается фрейм с type=message")
            continue

        text = data.get("text")
        if not isinstance(text, str) or not text.strip():
            await _error(websocket, session.id, "Текст сообщения не может быть пустым")
            continue

        text = text.strip()
        if len(text) > MAX_MESSAGE_LENGTH:
            await _error(websocket, session.id, f"Сообщение длиннее {MAX_MESSAGE_LENGTH} символов")
            continue

        try:
            user_message, bot_message = await save_exchange(db, session.id, text)
        except Exception:
            await db.rollback()
            logger.exception(f"Ошибка сохранения: session_id={session.id}")
            await _error(
                websocket, session.id, "Не удалось сохранить сообщение, попробуйте ещё раз"
            )
            continue

        logger.info(f"WS message: user_id={user.id}, session_id={session.id}, символов={len(text)}")
        await websocket.send_json(
            {
                "type": "message",
                "session_id": session.id,
                "user_message": MessageOut.model_validate(user_message).model_dump(mode="json"),
                "bot_message": MessageOut.model_validate(bot_message).model_dump(mode="json"),
            }
        )

    logger.info(f"WS closed: user_id={user.id}, session_id={session.id}")
    if websocket.client_state == WebSocketState.CONNECTED:
        await websocket.close()
