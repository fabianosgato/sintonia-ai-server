import os
import shutil
from pathlib import Path
from typing import Optional
from app.config import settings

# Diretório base para workspaces
WORKSPACES_BASE_DIR = os.path.join(os.getcwd(), "workspaces")


def get_user_workspace_dir(user_id: int) -> str:
    """Retorna o diretório do workspace do usuário."""
    return os.path.join(WORKSPACES_BASE_DIR, f"user_{user_id}")


def get_workspace_media_dir(user_id: int) -> str:
    """Retorna o diretório de mídia do workspace."""
    return os.path.join(get_user_workspace_dir(user_id), "media")


def get_workspace_uploads_dir(user_id: int) -> str:
    """Retorna o diretório de uploads do workspace."""
    return os.path.join(get_workspace_media_dir(user_id), "uploads")


def get_workspace_processed_dir(user_id: int) -> str:
    """Retorna o diretório de arquivos processados."""
    return os.path.join(get_workspace_media_dir(user_id), "processed")


def get_workspace_embeddings_dir(user_id: int) -> str:
    """Retorna o diretório de embeddings cacheados."""
    return os.path.join(get_workspace_media_dir(user_id), "embeddings")


def get_agent_md_path(user_id: int) -> str:
    """Retorna o caminho do AGENT.md do usuário."""
    return os.path.join(get_user_workspace_dir(user_id), "AGENT.md")


def ensure_user_workspace(user_id: int) -> dict:
    """
    Garante que o workspace do usuário existe.
    Cria estrutura completa se não existir.
    Retorna dict com os caminhos criados.
    """
    workspace_dir = get_user_workspace_dir(user_id)
    media_dir = get_workspace_media_dir(user_id)
    uploads_dir = get_workspace_uploads_dir(user_id)
    processed_dir = get_workspace_processed_dir(user_id)
    embeddings_dir = get_workspace_embeddings_dir(user_id)
    
    dirs = [
        workspace_dir,
        media_dir,
        uploads_dir,
        processed_dir,
        embeddings_dir
    ]
    
    created = []
    for d in dirs:
        if not os.path.exists(d):
            os.makedirs(d, exist_ok=True)
            created.append(d)
    
    # Cria AGENT.md padrão se não existir
    agent_md_path = get_agent_md_path(user_id)
    if not os.path.exists(agent_md_path):
        default_agent_md = f"""# AGENT Profile - User {user_id}

## Identity
- **Name**: Sintonia AI Assistant
- **Role**: Personal AI Assistant for user {user_id}
- **Language**: Portuguese (pt-BR)

## Capabilities
- Chat with context from uploaded documents (RAG)
- File upload and text extraction (PDF, DOCX, TXT, images with OCR)
- Code assistance and technical questions
- General knowledge and reasoning

## Behavior Guidelines
- Always cite sources when using document context: [Documento: nome.ext]
- Be helpful, accurate, and concise
- Ask for clarification when needed
- Respect user privacy and data ownership

## RAG Configuration
- Embedding Provider: {settings.rag_embedding_provider}
- Top-K Retrieval: {settings.rag_top_k}
- Chunk Size: {settings.rag_chunk_size} tokens
- Chunk Overlap: {settings.rag_chunk_overlap} tokens

## Workspace Structure
- media/
  - uploads/     # Original uploaded files
  - processed/   # Extracted text content
  - embeddings/  # Cached embeddings for fast retrieval

## User Preferences
- Language: Portuguese (pt-BR)
- Timezone: America/Sao_Paulo
- Date Format: DD/MM/YYYY

---
*Generated automatically by Sintonia AI Server*
"""
        with open(agent_md_path, "w", encoding="utf-8") as f:
            f.write(default_agent_md)
        created.append(agent_md_path)
    
    return {
        "workspace_dir": workspace_dir,
        "media_dir": media_dir,
        "uploads_dir": uploads_dir,
        "processed_dir": processed_dir,
        "embeddings_dir": embeddings_dir,
        "agent_md_path": agent_md_path,
        "created": created
    }


def save_uploaded_file(user_id: int, original_filename: str, content: bytes) -> dict:
    """
    Salva arquivo no workspace do usuário.
    Retorna info do arquivo salvo.
    """
    ensure_user_workspace(user_id)
    
    uploads_dir = get_workspace_uploads_dir(user_id)
    
    # Gera nome único
    import uuid
    file_ext = Path(original_filename).suffix
    unique_name = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(uploads_dir, unique_name)
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    return {
        "original_filename": original_filename,
        "stored_filename": unique_name,
        "file_path": file_path,
        "size": len(content)
    }


def save_processed_text(user_id: int, original_filename: str, extracted_text: str) -> str:
    """
    Salva texto extraído no diretório processed.
    Retorna o caminho do arquivo salvo.
    """
    ensure_user_workspace(user_id)
    
    processed_dir = get_workspace_processed_dir(user_id)
    
    # Nome baseado no arquivo original
    base_name = Path(original_filename).stem
    processed_filename = f"{base_name}_processed.txt"
    file_path = os.path.join(processed_dir, processed_filename)
    
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(extracted_text)
    
    return file_path


def get_agent_md_content(user_id: int) -> str:
    """Lê o conteúdo do AGENT.md do usuário."""
    agent_md_path = get_agent_md_path(user_id)
    if os.path.exists(agent_md_path):
        with open(agent_md_path, "r", encoding="utf-8") as f:
            return f.read()
    return ""


def update_agent_md(user_id: int, content: str) -> str:
    """Atualiza o AGENT.md do usuário."""
    ensure_user_workspace(user_id)
    agent_md_path = get_agent_md_path(user_id)
    with open(agent_md_path, "w", encoding="utf-8") as f:
        f.write(content)
    return agent_md_path


def list_workspace_files(user_id: int) -> list:
    """Lista todos os arquivos no workspace do usuário."""
    uploads_dir = get_workspace_uploads_dir(user_id)
    if not os.path.exists(uploads_dir):
        return []
    
    files = []
    for f in os.listdir(uploads_dir):
        file_path = os.path.join(uploads_dir, f)
        if os.path.isfile(file_path):
            stat = os.stat(file_path)
            files.append({
                "filename": f,
                "path": file_path,
                "size": stat.st_size,
                "modified": stat.st_mtime
            })
    return files


def get_workspace_stats(user_id: int) -> dict:
    """Retorna estatísticas do workspace do usuário."""
    ensure_user_workspace(user_id)
    
    uploads_dir = get_workspace_uploads_dir(user_id)
    processed_dir = get_workspace_processed_dir(user_id)
    embeddings_dir = get_workspace_embeddings_dir(user_id)
    
    uploads_count = len([f for f in os.listdir(uploads_dir) if os.path.isfile(os.path.join(uploads_dir, f))]) if os.path.exists(uploads_dir) else 0
    processed_count = len([f for f in os.listdir(processed_dir) if os.path.isfile(os.path.join(processed_dir, f))]) if os.path.exists(processed_dir) else 0
    embeddings_count = len([f for f in os.listdir(embeddings_dir) if os.path.isfile(os.path.join(embeddings_dir, f))]) if os.path.exists(embeddings_dir) else 0
    
    total_size = 0
    for d in [uploads_dir, processed_dir, embeddings_dir]:
        if os.path.exists(d):
            for f in os.listdir(d):
                fp = os.path.join(d, f)
                if os.path.isfile(fp):
                    total_size += os.path.getsize(fp)
    
    return {
        "user_id": user_id,
        "uploads_count": uploads_count,
        "processed_count": processed_count,
        "embeddings_count": embeddings_count,
        "total_size_bytes": total_size,
        "workspace_dir": get_user_workspace_dir(user_id)
    }