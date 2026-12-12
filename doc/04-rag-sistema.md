# Sistema RAG (Retrieval-Augmented Generation)

## 🎯 Visão Geral

O sistema RAG permite que o agente acesse e utilize o conteúdo de documentos enviados pelo usuário durante a conversa, fornecendo respostas baseadas no contexto dos documentos.

---

## 🏗️ Arquitetura do RAG

```
┌─────────────┐     Upload      ┌──────────────┐     Chunking     ┌─────────────┐
│   Arquivo   │ ─────────────► │  Extração    │ ─────────────►  │   Chunks    │
│  (PDF/DOC)  │                │   Texto      │   Semântico     │  (500 tok)  │
└─────────────┘                └──────────────┘                 └──────┬──────┘
                                                                       │
                                                                       ▼
┌─────────────┐     Consulta    ┌──────────────┐     Similaridade   ┌─────────────┐
│  Pergunta   │ ─────────────► │  Embedding   │ ◄───────────────── │  Embeddings │
│  do Usuário │                │  (Ollama)    │    Cosseno         │  (Chunks)   │
└─────────────┘                └──────────────┘                    └─────────────┘
                                                                       │
                                                                       ▼
                                                             ┌─────────────────┐
                                                             │  Contexto RAG   │
                                                             │ (Top-K chunks)  │
                                                             └────────┬────────┘
                                                                      │
                                                                      ▼
                                                           ┌──────────────────┐
                                                           │   NVIDIA NIM    │
                                                           │  (Chat + RAG)   │
                                                           └──────────────────┘
```

---

## ⚙️ Configuração

### Variáveis de Ambiente

```ini
# Provider de embeddings: "ollama" (local) ou "nim" (cloud)
RAG_EMBEDDING_PROVIDER=ollama

# Top-K chunks retornados
RAG_TOP_K=5

# Tamanho alvo do chunk (tokens)
RAG_CHUNK_SIZE=500

# Overlap entre chunks adjacentes
RAG_CHUNK_OVERLAP=50

# Habilitar/desabilitar RAG
RAG_ENABLED=true
```

---

## 🔄 Pipeline de Processamento

### 1. Extração de Texto

| Tipo | Biblioteca | Detalhes |
|------|------------|----------|
| PDF | PyPDF | Extrai texto página por página |
| DOCX | Mammoth | Preserva estrutura |
| DOC (legado) | Mammoth | Conversão básica |
| Imagens | Tesseract OCR | Português (`lang="por"`) |
| Texto/MD/CSV/JSON | Leitura direta | UTF-8 |

### 2. Chunking Semântico

```python
# Estratégia:
# 1. Split por headers Markdown (# ## ###)
# 2. Split por parágrafos (\n\n)
# 3. Merge chunks até ~500 tokens
# 4. Overlap de 50 tokens entre chunks adjacentes
# 5. Split forçado por sentenças se > 750 tokens
```

### 3. Embeddings

| Provider | Modelo | Dimensões | Latência |
|----------|--------|-----------|----------|
| **Ollama (local)** | qwen3-embedding:0.6b | 1024 | ~50ms |
| NVIDIA NIM | nvidia/embedding-v1 | 1024 | ~200ms |

---

## 🔍 Retrieval (Busca)

### Processo

1. **Embedding da query** → Vetor 1024 dims
2. **Busca chunks da sessão** → `SELECT * FROM document_chunks WHERE session_id = ?`
3. **Fallback opcional** → Busca em outras sessões do mesmo usuário
3. **Cosine Similarity** → `cosine(a, b) = dot(a,b) / (||a|| * ||b||)`
4. **Top-K** → Ordena por score desc, retorna top-K

### Fallback Inteligente

```python
# Se não encontrar chunks na sessão atual:
if not chunks and user_id:
    # Busca em TODAS as outras sessões do usuário
    chunks = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.user_id == user_id)
        .where(DocumentChunk.session_id != session_id)
    )
```

> **Segurança:** Fallback **apenas** busca sessões do **mesmo usuário** (`user_id`). Nunca acessa dados de outros usuários.

---

## 💾 Persistência

### Tabela `document_chunks`

```sql
CREATE TABLE document_chunks (
    id CHAR(36) PRIMARY KEY,           -- UUID
    session_id CHAR(100) NOT NULL,     -- FK -> chat_sessions.id
    user_id INT NOT NULL,              -- FK -> users.id
    document_name VARCHAR(255) NOT NULL,
    chunk_index INT NOT NULL,          -- Ordem do chunk
    content TEXT NOT NULL,             -- Texto do chunk
    embedding JSON NOT NULL,           -- Vetor [float, ...] 1024 dims
    token_count INT,                   -- Tokens estimados
    created_at TIMESTAMP DEFAULT NOW(),
    
    FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_chunks_session (session_id),
    INDEX idx_chunks_user (user_id)
);
```

### Armazenamento de Embeddings

- **Formato:** JSON array `[0.1, -0.2, 0.3, ...]` (1024 floats)
- **Tipo MySQL:** `JSON` (nativo, indexável)
- **Tamanho:** ~4KB por embedding (1024 * 4 bytes)

---

## 💬 Integração no Chat

### Injeção de Contexto

```python
system_prompt = """Você é um assistente especializado. Use o contexto fornecido para responder.
Se o contexto não for relevante, responda baseado no seu conhecimento geral.
Sempre cite a fonte quando usar informações do contexto (ex: [Documento: nome.pdf]).

**IMPORTANTE: Responda SEMPRE em formato Markdown.**"""

messages = [
    {"role": "system", "content": system_prompt + rag_context},
    *history_messages,
    {"role": "user", "content": user_query}
]
```

### Formatação do Contexto

```
[CONTEXTO RECUPERADO DA SESSÃO]

--- Documento: curriculo.txt (trecho 0, relevância: 0.415) ---
Curriculo de Fabiano. Objetivo: Desenvolvedor PHP...

--- Documento: manual.pdf (trecho 2, relevância: 0.312) ---
A configuração do servidor requer...

[FIM DO CONTEXTO]
```

---

## 📊 Monitoramento e Logs

### Logs Estruturados

```json
{
  "timestamp": "2024-01-01T12:00:00Z",
  "level": "INFO",
  "message": "RAG retrieve: session=abc, query_len=50, total_chunks=10, returned=5, top_score=0.85"
}
```

### Logs de Debug (Automáticos)

```
RAG DEBUG: Starting retrieval for session_id=abc, query='...', provider=ollama
RAG DEBUG: Generating embedding for query via ollama
RAG DEBUG: Query embedding generated, dimension=1024
RAG DEBUG: Querying chunks for session_id=abc
RAG DEBUG: Found 10 chunks in session abc
RAG DEBUG: Chunk 0 (doc.pdf) score=0.85
RAG DEBUG: Chunk 1 (doc.pdf) score=0.72
RAG retrieve: session=abc, query_len=50, total_chunks=10, returned=5, top_score=0.8500
```

---

## 📏 Limites e Performance

| Parâmetro | Valor | Justificativa |
|-----------|-------|---------------|
| Chunk Size | 500 tokens | Balance contexto/tamanho |
| Chunk Overlap | 50 tokens | Continuidade semântica |
| Top-K | 5 | Contexto relevante sem ruído |
| Embedding Dim | 1024 | qwen3-embedding:0.6b |
| Max Tokens Chat | 8192 | Evita truncamento |
| Max File Size | 10MB | Limite upload |

### Performance Típica

| Operação | Tempo Médio |
|----------|-------------|
| Extração PDF (10 pág) | ~500ms |
| Chunking (10k chars) | ~50ms |
| Embeddings (10 chunks) | ~500ms (Ollama) |
| Similaridade (50 chunks) | ~5ms |
| Chat + RAG | 1-3s |

---

## 🔧 Personalização

### Ajustar Chunking

```python
# Em rag.py - RAGService.__init__
self.chunk_size = settings.rag_chunk_size      # Default: 500
self.chunk_overlap = settings.rag_chunk_overlap # Default: 50
```

### Ajustar Retrieval

```python
# No chat endpoint
retrieved_chunks = await rag_service.retrieve_context(
    session_id=session_id,
    query=message_data.content,
    top_k=settings.rag_top_k,  # Default: 5
    user_id=current_user.id,
    fallback_to_user_sessions=True
)
```

### Desabilitar RAG

```ini
# .env
RAG_ENABLED=false
```

---

## 🐛 Troubleshooting

| Problema | Diagnóstico | Solução |
|----------|-------------|---------|
| Chunks não salvos | Logs `chunks_created: 0` | Verifique `RAG_ENABLED=true` e texto extraído |
| Sem resultados | `retrieved_chunks_count: 0` | Verifique `session_id`, `user_id`, embeddings |
| Score baixo | Scores < 0.3 | Aumente `RAG_TOP_K`, diminua `CHUNK_SIZE` |
| Embedding falha | Erro Ollama/NIM | Verifique conectividade, modelo carregado |
| Fallback não funciona | `user_id` None | Passe `user_id` no `retrieve_context` |

---

## 📈 Métricas Sugeridas

| Métrica | Alerta |
|---------|--------|
| `chunks_created` por upload | > 0 |
| `retrieve_latency_ms` | < 500ms |
| `embedding_latency_ms` | < 1000ms |
| `finish_reason != stop` | > 5% das requisições |
| `chunks_retrieved` | > 0 para queries com documentos |