# Workspaces e Estrutura de Dados

## 🎯 Visão Geral

Cada usuário possui um **workspace isolado** no sistema de arquivos, seguindo o padrão do **OpenClaw**, contendo:
- Arquivos originais (uploads)
- Textos processados
- Embeddings cacheados
- Perfil do agente (AGENT.md)

---

## 📁 Estrutura de Diretórios

```
/app/workspaces/
└── user_{user_id}/
    ├── AGENT.md                 # Perfil do agente (estilo OpenClaw)
    └── media/
        ├── uploads/             # Arquivos originais
        │   └── {uuid}{ext}      # Nome único preservando extensão
        ├── processed/           # Textos extraídos
        │   └── {nome}_processed.txt
        └── embeddings/          # Cache de embeddings (futuro)
            └── {chunk_id}.json
```

---

## 📄 AGENT.md (Perfil do Agente)

### Localização
```
/app/workspaces/user_{user_id}/AGENT.md
```

### Formato Padrão

```markdown
# AGENT Profile - User {user_id}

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
```

---

## 🔧 Serviços de Workspace

### Módulo: `app/services/workspace.py`

```python
from app.services.workspace import (
    ensure_user_workspace,
    save_uploaded_file,
    save_processed_text,
    get_agent_md_content,
    get_workspace_uploads_dir,
    get_workspace_stats,
    list_workspace_files
)
```

### Funções Principais

| Função | Descrição |
|--------|-----------|
| `ensure_user_workspace(user_id)` | Cria estrutura completa se não existir |
| `save_uploaded_file(user_id, filename, content)` | Salva arquivo original em `media/uploads/` |
| `save_processed_text(user_id, filename, text)` | Salva texto extraído em `media/processed/` |
| `get_agent_md_content(user_id)` | Lê conteúdo do AGENT.md |
| `get_agent_md_path(user_id)` | Retorna caminho do AGENT.md |
| `get_workspace_stats(user_id)` | Estatísticas do workspace |
| `list_workspace_files(user_id)` | Lista arquivos em uploads |

---

## 📤 Fluxo de Upload

```python
# 1. Salva arquivo original no workspace
uploaded = save_uploaded_file(user_id, filename, content)
# Retorna: {original_filename, stored_filename, file_path, size}

# 2. Extrai texto
extracted_text = await extract_text(file_path, mime_type)

# 3. Salva texto processado
processed_path = save_processed_text(user_id, filename, extracted_text)

# 4. Processa RAG (chunks + embeddings + save no DB)
chunks_created = await rag_service.process_upload(
    session_id=session_id,
    user_id=user_id,
    file_name=filename,
    extracted_text=extracted_text
)

# 5. Envia para NIM com contexto
result = await nvidia_nim_client.chat_completions(...)
```

---

## 📁 Exemplos de Arquivos Gerados

### Upload Original
```
/app/workspaces/user_4/media/uploads/
└── a1b2c3d4-e5f6-7890-curriculo.pdf
```

### Texto Processado
```
/app/workspaces/user_4/media/processed/
└── curriculo_processed.txt
```
Conteúdo:
```
Curriculo de Fabiano. Objetivo: Desenvolvedor PHP. Experiencia: 10 anos...
```

### AGENT.md
```
/app/workspaces/user_4/AGENT.md
```

---

## 📊 Estatísticas do Workspace

```python
stats = get_workspace_stats(user_id)
# Retorna:
{
    "user_id": 4,
    "uploads_count": 5,
    "processed_count": 5,
    "embeddings_count": 0,
    "total_size_bytes": 1048576,
    "workspace_dir": "/app/workspaces/user_4"
}
```

---

## 🔒 Isolamento e Segurança

### Isolamento por Usuário
- Cada usuário só acessa **seu próprio workspace** (`user_{id}`)
- Verificação de ownership em todas as operações
- Fallback RAG **apenas** busca sessões do mesmo `user_id`

### Permissões de Arquivo
```bash
# Container roda como appuser (uid=999)
# Diretórios criados com ownership appuser:appuser
docker exec -u root sintonia-api chown -R appuser:appuser /app/workspaces
```

### Backup e Persistência
```yaml
# docker-compose.yml - Volumes persistentes
volumes:
  - ./workspaces:/app/workspaces  # Host bind mount
  # OU volume nomeado:
  # workspaces_data:/app/workspaces
```

---

## 🔧 API de Workspace (Futuro)

### Endpoints Planejados

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `GET /api/workspace/stats` | GET | Estatísticas do workspace |
| `GET /api/workspace/files` | GET | Listar arquivos |
| `GET /api/workspace/agent-md` | GET | Ler AGENT.md |
| `PUT /api/workspace/agent-md` | PUT | Atualizar AGENT.md |
| `DELETE /api/workspace/files/{filename}` | DELETE | Remover arquivo |

---

## 🔄 Sincronização com OpenClaw

O formato `AGENT.md` é compatível com **OpenClaw**:

| Campo OpenClaw | Sintonia AI |
|----------------|-------------|
| `IDENTITY.md` | `AGENT.md` (seção Identity) |
| `MEMORY.md` | Banco `messages` + `document_chunks` |
| `WORKSPACE/media` | `media/` (uploads + processed) |
| `AGENTS.md` | Configuração em `AGENT.md` + `.env` |

---

## 📈 Monitoramento

### Métricas de Workspace

```prometheus
# Uso de disco por usuário
workspace_disk_usage_bytes{user_id="4"} 1048576

# Contagem de arquivos
workspace_files_total{user_id="4", type="uploads"} 5
workspace_files_total{user_id="4", type="processed"} 5

# Tamanho médio arquivo
workspace_avg_file_size_bytes{user_id="4"} 209715
```

### Alertas Sugeridos

| Métrica | Threshold | Ação |
|---------|-----------|------|
| `disk_usage > 1GB` | Warning | Limpeza arquivos antigos |
| `uploads_count > 1000` | Warning | Arquivamento |
| `embeddings_count = 0` com uploads > 0 | Warning | Verificar pipeline RAG |

---

## 🔧 Manutenção

### Limpeza de Arquivos Antigos

```bash
# Arquivos > 90 dias sem sessão associada
find /app/workspaces -name "*.pdf" -mtime +90 -delete

# Limpar processed sem chunks no DB
# (script customizado necessário)
```

### Reconstruir Embeddings

```python
# Reprocessar todos os chunks de um usuário
async def rebuild_user_embeddings(user_id: int):
    chunks = await db.execute(
        select(DocumentChunk).where(DocumentChunk.user_id == user_id)
    )
    for chunk in chunks.scalars():
        # Re-embed
        embeddings = await ollama_client.create_embeddings([chunk.content])
        chunk.embedding = embeddings[0]
    await db.commit()
```

---

## 📋 Checklist de Deploy

- [ ] Diretório `/app/workspaces` com permissões `appuser:appuser`
- [ ] Volume persistente configurado no Docker Compose
- [ ] Ollama rodando e modelo `qwen3-embedding:0.6b` carregado
- [ ] Permissões de escrita em `/tmp/sintonia-uploads`
- [ ] Backup automático configurado para `/app/workspaces`