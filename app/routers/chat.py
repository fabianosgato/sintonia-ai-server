import json
import os
from datetime import datetime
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
from app.services import nvidia_nim_client, RAGService
from loguru import logger

router = APIRouter(prefix="/chat", tags=["chat"])

# Diretório para logs de chat - usa /tmp que é writable no container
CHAT_LOGS_DIR = "/tmp/sintonia-chat-logs"
os.makedirs(CHAT_LOGS_DIR, exist_ok=True)


def log_chat_interaction(user_id: int, session_id: str, query: str, 
                         retrieved_chunks: list, response: str, 
                         payload: dict = None):
    """Salva log detalhado da interação do chat em arquivo JSON."""
    try:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "user_id": user_id,
            "session_id": session_id,
            "query": query,
            "query_length": len(query),
            "retrieved_chunks_count": len(retrieved_chunks) if retrieved_chunks else 0,
            "chunks_details": [
                {
                    "document_name": c.get("document_name", "unknown"),
                    "chunk_index": c.get("chunk_index", -1),
                    "score": c.get("score", 0),
                    "content_preview": c.get("content", "")[:100]
                }
                for c in (retrieved_chunks or [])
            ],
            "response": response,
            "response_length": len(response),
            "payload_received": {
                "session_id": payload.get("session_id") if payload else None,
                "content_length": len(payload.get("content", "")) if payload else None
            } if payload else None,
            "rag_enabled": settings.rag_enabled,
            "embedding_provider": settings.rag_embedding_provider
        }
        
        # Arquivo de log por sessão
        session_log_file = os.path.join(CHAT_LOGS_DIR, f"session_{session_id}.json")
        
        # Lê logs existentes
        existing_logs = []
        if os.path.exists(session_log_file):
            try:
                with open(session_log_file, "r", encoding="utf-8") as f:
                    existing_logs = json.load(f)
            except:
                existing_logs = []
        
        # Adiciona novo log
        existing_logs.append(log_entry)
        
        # Salva (mantém últimos 1000 entradas)
        with open(session_log_file, "w", encoding="utf-8") as f:
            json.dump(existing_logs[-1000:], f, ensure_ascii=False, indent=2)
        
        # Log global (todos os usuários)
        global_log_file = os.path.join(CHAT_LOGS_DIR, f"global_{datetime.utcnow().strftime('%Y%m%d')}.json")
        global_logs = []
        if os.path.exists(global_log_file):
            try:
                with open(global_log_file, "r", encoding="utf-8") as f:
                    global_logs = json.load(f)
            except:
                global_logs = []
        global_logs.append(log_entry)
        with open(global_log_file, "w", encoding="utf-8") as f:
            json.dump(global_logs[-5000:], f, ensure_ascii=False, indent=2)
            
    except Exception as e:
        logger.error(f"Error saving chat log: {e}")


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
        logger.info(f"Creating new session for user {current_user.id}")

        new_session = ChatSession(
            id=str(uuid4()),
            user_id=current_user.id,
            title="Nova conversa",
        )
        db.add(new_session)
        await db.flush()
        session_id = new_session.id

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

    # ---- RAG: Recuperar contexto relevante da sessão ----
    rag_context = ""
    if settings.rag_enabled:
        logger.info(f"RAG DEBUG: Starting retrieval for session_id={session_id}, query='{message_data.content[:50]}...', provider={settings.rag_embedding_provider}")
        rag_service = RAGService(db)
        logger.info(f"RAG DEBUG: RAGService created, embedding_provider={rag_service.embedding_provider}")
        retrieved_chunks = await rag_service.retrieve_context(
            session_id=session_id,
            query=message_data.content,
            top_k=settings.rag_top_k,
            user_id=current_user.id,
            fallback_to_user_sessions=True,
        )
        logger.info(f"RAG DEBUG: Retrieved {len(retrieved_chunks) if retrieved_chunks else 0} chunks")
        if retrieved_chunks:
            rag_context = rag_service.format_context_for_prompt(retrieved_chunks)
            logger.info(f"RAG: Retrieved {len(retrieved_chunks)} chunks for session {session_id}")
            logger.info(f"RAG DEBUG: Context preview: {rag_context[:200]}...")
        else:
            logger.warning(f"RAG DEBUG: No chunks found for session {session_id} with query '{message_data.content[:50]}...'")

    # Buscar histórico da conversa (incluindo a mensagem que acabamos de salvar)
    history_result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at)
    )
    history_messages = history_result.scalars().all()

    # Construir mensagens para NIM
    system_prompt = """Você é um assistente especializado. Use o contexto fornecido para responder.
Se o contexto não for relevante, responda baseado no seu conhecimento geral.
Sempre cite a fonte quando usar informações do contexto (ex: [Documento: nome.pdf]).

**IMPORTANTE: Responda SEMPRE em formato Markdown.**
- Use **negrito** para destaques importantes
- Use *itálico* para ênfase
- Use `código inline` para termos técnicos
- Use blocos de código ```linguagem``` para exemplos de código
- Use listas com - ou 1. para enumerações
- Use tabelas | Coluna 1 | Coluna 2 | para dados tabulares
- Use > para citações
- Use --- para separadores horizontais
- Mantenha formatação limpa e legível"""

    messages = [
        {"role": "system", "content": system_prompt + rag_context},
    ]

    # Adicionar histórico
    for msg in history_messages:
        messages.append({"role": msg.role.value, "content": msg.content})

    # Log do payload recebido para debug
    payload_debug = {
        "session_id": message_data.session_id,
        "content": message_data.content
    }
    logger.info(f"CHAT DEBUG: Received payload - session_id={message_data.session_id}, user_id={current_user.id}, content_length={len(message_data.content)}")

    # Enviar para NVIDIA NIM (aumenta max_tokens para evitar truncamento)
    try:
        result = await nvidia_nim_client.chat_completions(messages=messages, max_tokens=8192)
        assistant_content = result.get("content", "")
        finish_reason = result.get("finish_reason", "unknown")
        if finish_reason != "stop":
            logger.warning(f"CHAT: NIM finish_reason={finish_reason}, content_len={len(assistant_content)}")
    except Exception as e:
        logger.error(f"NIM chat_completions error: {e}")
        raise HTTPException(status_code=500, detail="Erro ao processar mensagem com IA")

    # Salvar resposta do assistente
    assistant_message = Message(
        session_id=session_id,
        user_id=current_user.id,
        role=MessageRole.ASSISTANT,
        content=assistant_content,
    )
    db.add(assistant_message)

    # Atualizar título da sessão se for a primeira mensagem
    if session.title == "Nova conversa":
        session.title = message_data.content[:50]

    await db.commit()

    # Log da interação completa para debug
    log_chat_interaction(
        user_id=current_user.id,
        session_id=session_id,
        query=message_data.content,
        retrieved_chunks=retrieved_chunks if 'retrieved_chunks' in locals() else None,
        response=assistant_content,
        payload=payload_debug
    )

    return ChatResponse(
        session_id=session_id,
        message=MessageResponse(
            id=0,
            session_id=session_id,
            role="assistant",
            content=assistant_content,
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