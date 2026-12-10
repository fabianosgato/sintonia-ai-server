from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from uuid import uuid4
from app.database import get_db
from app.auth import get_current_user
from app.models import User, ChatSession, Message, MessageRole
from app.schemas import (
    ChatSessionResponse,
    MessageCreate,
    MessageResponse,
    ChatResponse,
    ChatListResponse,
    MessagesResponse,
)
from app.config import settings
from app.services import openclaw_client
from loguru import logger

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/sessions", response_model=ChatListResponse)
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(desc(ChatSession.updated_at))
        .limit(50)
    )
    sessions = result.scalars().all()

    session_responses = []
    for session in sessions:
        last_msg_result = await db.execute(
            select(Message.content)
            .where(Message.session_id == session.id)
            .order_by(desc(Message.created_at))
            .limit(1)
        )
        last_msg = last_msg_result.first()

        session_responses.append(ChatSessionResponse(
            id=session.id,
            title=session.title,
            created_at=session.created_at.isoformat() if session.created_at else None,
            updated_at=session.updated_at.isoformat() if session.updated_at else None,
            last_message=last_msg[0] if last_msg else None,
        ))

    return ChatListResponse(sessions=session_responses)


@router.post("/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    new_session = ChatSession(
        id=str(uuid4()),
        user_id=current_user.id,
        title="Nova conversa",
    )

    db.add(new_session)
    await db.commit()
    await db.refresh(new_session)

    return ChatSessionResponse(
        id=new_session.id,
        title=new_session.title,
        created_at=new_session.created_at.isoformat() if new_session.created_at else None,
        updated_at=new_session.updated_at.isoformat() if new_session.updated_at else None,
        last_message=None,
    )


@router.get("/sessions/{session_id}", response_model=ChatSessionResponse)
async def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    return ChatSessionResponse(
        id=session.id,
        title=session.title,
        created_at=session.created_at.isoformat() if session.created_at else None,
        updated_at=session.updated_at.isoformat() if session.updated_at else None,
        last_message=None,
    )


@router.get("/sessions/{session_id}/messages", response_model=MessagesResponse)
async def get_messages(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Verificar ownership
    result = await db.execute(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at)
    )
    messages = result.scalars().all()

    return MessagesResponse(messages=[
        MessageResponse(
            id=m.id,
            session_id=m.session_id,
            role=m.role.value,
            content=m.content,
            created_at=m.created_at.isoformat() if m.created_at else None,
        ) for m in messages
    ])


@router.post("/chat", response_model=ChatResponse)
async def send_message(
    message_data: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Obter ou criar session_id
    session_id = message_data.session_id
    if not session_id:
        logger.info(f"agentId: {current_user.agent_id}")
        logger.info(f"current_user.id: {str(current_user.id)}")

        session = await openclaw_client.create_session(current_user.agent_id, str(current_user.id))
        session_id = session["id"]

        new_session = ChatSession(
            id=session_id,
            user_id=current_user.id,
            title="Nova conversa",
        )
        db.add(new_session)
        await db.flush()

    # Verificar ownership da sessão
    result = await db.execute(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=403, detail="Sessão não encontrada ou acesso negado")

    # Salvar mensagem do usuário
    user_message = Message(
        session_id=session_id,
        user_id=current_user.id,
        role=MessageRole.USER,
        content=message_data.content,
    )
    db.add(user_message)
    await db.flush()  # Garante que a mensagem tenha ID

    # Buscar histórico da conversa (incluindo a mensagem que acabamos de salvar)
    history_result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at)
    )
    history_messages = history_result.scalars().all()

    # Converter para formato OpenAI: [{"role": "user|assistant", "content": "..."}, ...]
    message_history = [
        {"role": msg.role.value, "content": msg.content}
        for msg in history_messages
    ]

    # Enviar para o OpenClaw via HTTP com histórico completo
    agent_id = current_user.agent_id or settings.openclaw_default_agent_id
    result = await openclaw_client.send_message(
        session_id,
        message_data.content,
        agent_id=agent_id,
        message_history=message_history[:-1],  # Exclui a última (msg atual já vai no payload)
    )

    # Salvar resposta do assistente
    assistant_message = Message(
        session_id=session_id,
        user_id=current_user.id,
        role=MessageRole.ASSISTANT,
        content=result.get("message", {}).get("content", ""),
    )
    db.add(assistant_message)

    # Atualizar título da sessão se for a primeira mensagem
    if session.title == "Nova conversa":
        session.title = message_data.content[:50]

    await db.commit()

    return ChatResponse(
        session_id=session_id,
        message=MessageResponse(
            id=0,
            session_id=session_id,
            role="assistant",
            content=result.get("message", {}).get("content", ""),
            created_at=None,
        ),
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    await db.delete(session)
    await db.commit()