from pydantic import BaseModel, field_validator, Field
from typing import Optional, List
from datetime import datetime


class ConversationCreate(BaseModel):
    user_id: Optional[int] = Field(None, gt=0, description="ID пользователя (должно быть положительным)")


class MessageCreate(BaseModel):
    conv_id: int = Field(..., gt=0, description="ID беседы (должно быть положительным)")
    role: str = Field(..., description="Роль отправителя")
    text: str = Field(..., min_length=1, max_length=10000, description="Текст сообщения (1-10000 символов)")

    @field_validator('role')
    @classmethod
    def validate_role(cls, v: str) -> str:
        allowed_roles = ['user', 'assistant', 'system']
        if v.lower() not in allowed_roles:
            raise ValueError(f'Роль должна быть одной из: {", ".join(allowed_roles)}')
        return v.lower()

    @field_validator('text')
    @classmethod
    def validate_text(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Текст сообщения не может быть пустым')
        if len(v) > 10000:
            raise ValueError('Текст сообщения не должен превышать 10000 символов')
        return v.strip()


class MessageResponse(BaseModel):
    id: int
    conv_id: int
    role: str
    text: str
    created_at: datetime

    class Config:
        from_attributes = True


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000, description="Сообщение пользователя (1-10000 символов)")
    conversation_id: Optional[int] = Field(None, gt=0, description="ID существующей беседы")
    user_id: Optional[int] = Field(None, gt=0, description="ID пользователя")

    @field_validator('message')
    @classmethod
    def validate_message(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Сообщение не может быть пустым')
        if len(v) > 10000:
            raise ValueError('Сообщение не должно превышать 10000 символов')
        return v.strip()


class ChatResponse(BaseModel):
    response: str
    conversation_id: int
    recommended_places: List[dict] = []
    explanation: Optional[str] = None

