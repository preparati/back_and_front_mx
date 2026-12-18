from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_serializer

MAX_PASSWORD_LENGTH = 72
MAX_MESSAGE_LENGTH = 2000


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=MAX_PASSWORD_LENGTH)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class TimestampedOut(BaseModel):
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class UserOut(TimestampedOut):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class ChatSessionOut(TimestampedOut):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str


class MessageOut(TimestampedOut):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: Literal["user", "bot"]
    text: str


class ChatHistoryResponse(BaseModel):
    session_id: int
    messages: list[MessageOut]
