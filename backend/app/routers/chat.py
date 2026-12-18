import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import ChatSession, Message, User
from app.schemas import ChatHistoryResponse, ChatSessionOut, MessageOut
from app.services import create_chat_session, get_owned_session

logger = logging.getLogger("app")
router = APIRouter(prefix="/chat", tags=["Чат"])


@router.post("/session", response_model=ChatSessionOut, status_code=201)
async def create_session(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatSession:
    session = await create_chat_session(db, current_user)
    logger.info(f"Сессия: id={session.id}, user_id={current_user.id}")
    return session


@router.get("/history/{session_id}", response_model=ChatHistoryResponse)
async def get_history(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatHistoryResponse:
    session = await get_owned_session(db, session_id, current_user.id)
    messages = (
        await db.scalars(
            select(Message).where(Message.session_id == session.id).order_by(Message.id)
        )
    ).all()
    logger.info(
        f"История: session_id={session.id}, user_id={current_user.id}, сообщений={len(messages)}"
    )
    return ChatHistoryResponse(
        session_id=session.id,
        messages=[MessageOut.model_validate(message) for message in messages],
    )
