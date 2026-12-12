from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from uuid import uuid4
import os
import shutil
from pathlib import Path
import logging
from app.config import settings
from app.database import get_db
from app.auth import get_current_user
from app.models import User, ChatSession, Message, MessageRole
from app.schemas import UploadAllowedTypesResponse, UploadResponse, MessageResponse
from app.services import nvidia_nim_client, extract_text, RAGService, save_uploaded_file, save_processed_text, ensure_user_workspace


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/upload", tags=["upload"])

ALLOWED_MIMES = [
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "text/plain",
    "text/markdown",
    "text/csv",
    "application/json",
    "image/png",
    "image/jpeg",
    "image/gif",
    "image/webp",
    "image/bmp",
    "image/tiff",
]

ALLOWED_EXTS = [
    ".pdf", ".docx", ".doc", ".txt", ".md", ".csv", ".json",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff",
]


@router.get("/allowed-types", response_model=UploadAllowedTypesResponse)
async def get_allowed_types():
    return UploadAllowedTypesResponse(
        mime_types=ALLOWED_MIMES,
        extensions=ALLOWED_EXTS,
        max_size=settings.max_file_size,
    )


@router.post("", response_model=UploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    session_id: str = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Validate file type
    ext = Path(file.filename).suffix.lower()
    if file.content_type not in ALLOWED_MIMES and ext not in ALLOWED_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipo de arquivo não permitido: {file.content_type}",
        )

    # Validate file size
    content = await file.read()
    if len(content) > settings.max_file_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Arquivo muito grande (máx. {settings.max_file_size / 1024 / 1024}MB)",
        )

    # Save file to user workspace
    uploaded_file = save_uploaded_file(current_user.id, file.filename, content)
    temp_path = Path(uploaded_file["file_path"])

    try:
        # Extract text
        extracted_text = await extract_text(str(temp_path), file.content_type or "application/octet-stream")

        if not extracted_text or not extracted_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não foi possível extrair texto do arquivo",
            )

        # Save processed text to workspace
        processed_path = save_processed_text(current_user.id, file.filename, extracted_text)
        logger.info(f"Upload: Saved processed text to {processed_path}")

        # Get or create session
        final_session_id = session_id
        if not final_session_id:
            # Try to reuse the user's most recent session
            recent_session_result = await db.execute(
                select(ChatSession)
                .where(ChatSession.user_id == current_user.id)
                .order_by(desc(ChatSession.updated_at))
                .limit(1)
            )
            recent_session = recent_session_result.scalar_one_or_none()
            
            if recent_session:
                final_session_id = recent_session.id
                logger.info(f"Upload: Reusing recent session {final_session_id} for user {current_user.id}")
            else:
                new_session = ChatSession(
                    id=str(uuid4()),
                    user_id=current_user.id,
                    title="Nova conversa",
                )
                db.add(new_session)
                await db.flush()
                final_session_id = new_session.id
                logger.info(f"Upload: Created new session {final_session_id} for user {current_user.id}")

        # ---- RAG: Processar documento para chunks + embeddings ----
        chunks_created = 0
        if settings.rag_enabled and extracted_text.strip():
            rag_service = RAGService(db)
            chunks_created = await rag_service.process_upload(
                session_id=final_session_id,
                user_id=current_user.id,
                file_name=file.filename,
                extracted_text=extracted_text,
            )
            logger.info(f"RAG: Created {chunks_created} chunks for upload in session {final_session_id}")

        # Prepare message with file context
        file_info = f"[Arquivo: {file.filename} ({file.content_type})]\n---\n{extracted_text[:50000]}"

        # ---- RAG: Recuperar contexto relevante da sessão (opcional para upload) ----
        rag_context = ""
        if settings.rag_enabled and session_id:
            rag_service = RAGService(db)
            retrieved_chunks = await rag_service.retrieve_context(
                session_id=final_session_id,
                query=f"Resumo do arquivo {file.filename}: {extracted_text[:500]}",
                top_k=settings.rag_top_k,
            )
            if retrieved_chunks:
                rag_context = rag_service.format_context_for_prompt(retrieved_chunks)
                logger.info(f"RAG Upload: Retrieved {len(retrieved_chunks)} chunks for session {final_session_id}")

        # Buscar histórico se session_id foi fornecido
        message_history = None
        if session_id:
            history_result = await db.execute(
                select(Message)
                .where(Message.session_id == final_session_id)
                .order_by(Message.created_at)
            )
            history_messages = history_result.scalars().all()
            message_history = [
                {"role": msg.role.value, "content": msg.content}
                for msg in history_messages
            ]

        # Send to NVIDIA NIM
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

        try:
            result = await nvidia_nim_client.chat_completions(
                messages=[
                    {"role": "system", "content": system_prompt + rag_context},
                    {"role": "user", "content": file_info},
                ],
                message_history=message_history,
                max_tokens=8192,
            )
            assistant_content = result.get("content", "")
            finish_reason = result.get("finish_reason", "unknown")
            if finish_reason != "stop":
                logger.warning(f"UPLOAD: NIM finish_reason={finish_reason}, content_len={len(assistant_content)}")
        except Exception as e:
            logger.error(f"NIM chat_completions error: {e}")
            raise HTTPException(status_code=500, detail="Erro ao processar arquivo com IA")

        # Salvar mensagem do usuário (file_info)
        user_message = Message(
            session_id=final_session_id,
            user_id=current_user.id,
            role=MessageRole.USER,
            content=file_info,
        )
        db.add(user_message)

        # Salvar resposta do assistente
        assistant_message = Message(
            session_id=final_session_id,
            user_id=current_user.id,
            role=MessageRole.ASSISTANT,
            content=assistant_content,
        )
        db.add(assistant_message)

        # Atualizar título da sessão se for a primeira mensagem
        session_result = await db.execute(
            select(ChatSession).where(ChatSession.id == final_session_id)
        )
        session = session_result.scalar_one_or_none()
        if session and session.title == "Nova conversa":
            session.title = f"Upload: {file.filename[:40]}"

        await db.commit()

        return UploadResponse(
            success=True,
            file_name=file.filename,
            mime_type=file.content_type or "application/octet-stream",
            size=len(content),
            extracted_chars=len(extracted_text),
            chunks_created=chunks_created,  # NOVO campo
            session_id=final_session_id,
            message=MessageResponse(
                id=0,  # Will be set by DB
                session_id=final_session_id,
                role="assistant",
                content=assistant_content,
                created_at=None,  # Will be set by DB
            ),
        )
    finally:
        # Cleanup temp file
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)