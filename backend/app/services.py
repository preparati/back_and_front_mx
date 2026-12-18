from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import get_bot_reply
from app.exceptions import ForbiddenError, NotFoundError
from app.models import ChatSession, Message, User


async def create_chat_session(db: AsyncSession, user: User) -> ChatSession:
    title = f"Диалог от {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    session = ChatSession(user_id=user.id, title=title)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def get_owned_session(db: AsyncSession, session_id: int, user_id: int) -> ChatSession:
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise NotFoundError("Сессия чата не найдена")
    if session.user_id != user_id:
        raise ForbiddenError("Нет доступа к чужой сессии чата")
    return session


async def save_exchange(db: AsyncSession, session_id: int, text: str) -> tuple[Message, Message]:
    user_message = Message(session_id=session_id, sender="user", text=text)
    bot_message = Message(session_id=session_id, sender="bot", text=get_bot_reply(text))
    db.add_all([user_message, bot_message])
    await db.commit()
    await db.refresh(user_message)
    await db.refresh(bot_message)
    return user_message, bot_message
