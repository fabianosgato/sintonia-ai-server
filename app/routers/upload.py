from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import uuid4
import os
import shutil
from pathlib import Path
from app.config import settings
from app.database import get_db
from app.auth import get_current_user
from app.models import User, ChatSession, Message, MessageRole
from app.schemas import UploadAllowedTypesResponse, UploadResponse, MessageResponse
from app.services import openclaw_client, extract_text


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

    # Save temp file
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    safe_name = f"{uuid4()}-{file.filename.replace(' ', '_')}"
    temp_path = upload_dir / safe_name

    with open(temp_path, "wb") as f:
        f.write(content)

    try:
        # Extract text
        extracted_text = await extract_text(str(temp_path), file.content_type or "application/octet-stream")

        if not extracted_text or not extracted_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não foi possível extrair texto do arquivo",
            )

        # Prepare message with file context
        file_info = f"[Arquivo: {file.filename} ({file.content_type})]\n---\n{extracted_text[:50000]}"

        # Get or create session
        final_session_id = session_id
        if not final_session_id:
            session = await openclaw_client.create_session(current_user.agent_id, str(current_user.id))
            final_session_id = session.get("id", str(uuid4()))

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

        # Send to OpenClaw (usa timeout maior para uploads)
        result = await openclaw_client.send_message(
            final_session_id,
            file_info,
            is_upload=True,
            message_history=message_history,
        )

        return UploadResponse(
            success=True,
            file_name=file.filename,
            mime_type=file.content_type or "application/octet-stream",
            size=len(content),
            extracted_chars=len(extracted_text),
            session_id=final_session_id,
            message=MessageResponse(
                id=0,  # Will be set by DB
                session_id=final_session_id,
                role="assistant",
                content=result.get("message", {}).get("content", ""),
                created_at=None,  # Will be set by DB
            ),
        )
    finally:
        # Cleanup temp file
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)