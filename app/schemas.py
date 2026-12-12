from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional, List
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


# Auth
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=100)
    name: str = Field(min_length=1, max_length=100)
    workspace_name: str = Field(min_length=1, max_length=100)
    agent_id: str = Field(min_length=1, max_length=100)
    role: UserRole = UserRole.USER


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserChangePassword(BaseModel):
    current_password: str = Field(min_length=6, max_length=100)
    new_password: str = Field(min_length=6, max_length=100)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    workspace_name: str
    agent_id: str
    role: UserRole
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# Chat
class ChatSessionCreate(BaseModel):
    pass  # No fields needed, uses current user's agent_id


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    last_message: Optional[str] = None


class MessageCreate(BaseModel):
    content: str = Field(min_length=1)
    session_id: Optional[str] = None


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    role: MessageRole
    content: str
    created_at: Optional[datetime] = None


class ChatResponse(BaseModel):
    session_id: str
    message: MessageResponse


class ChatListResponse(BaseModel):
    sessions: List[ChatSessionResponse]


class MessagesResponse(BaseModel):
    messages: List[MessageResponse]


# Upload
class UploadAllowedTypesResponse(BaseModel):
    mime_types: List[str]
    extensions: List[str]
    max_size: int


class UploadResponse(BaseModel):
    success: bool
    file_name: str
    mime_type: str
    size: int
    extracted_chars: int
    chunks_created: int = 0
    session_id: str
    message: MessageResponse


# Health
class HealthResponse(BaseModel):
    status: str
    database: str