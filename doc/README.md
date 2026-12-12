# 📚 Documentação do Sintonia AI Server

Bem-vindo à documentação do **Sintonia AI Server** - Backend API para o portal Sintonia AI.

---

## 📚 Índice da Documentação

| Documento | Descrição |
|-----------|-----------|
| [01-visao-geral.md](01-visao-geral.md) | Arquitetura, stack tecnológica e funcionalidades |
| [02-instalacao-configuracao.md](02-instalacao-configuracao.md) | Guia completo de instalação (Docker/Local) |
| [03-api-reference.md](03-api-reference.md) | Referência completa da API REST |
| [04-rag-sistema.md](04-rag-sistema.md) | Documentação do sistema RAG |
| [05-workspaces.md](05-workspaces.md) | Estrutura de workspaces e AGENT.md |
| [06-troubleshooting.md](06-troubleshooting.md) | Solução de problemas e FAQ |

---

## 🚀 Início Rápido

```bash
# 1. Clone e configure
git clone <repo>
cd sintonia-ai-server
cp .env.example .env
# Edite .env com suas credenciais

# 2. Suba com Docker
docker-compose up -d --build

# 3. Teste
curl http://localhost:3001/health
# {"status":"ok","database":"connected"}
```

---

## 🔗 Endpoints Principais

| Categoria | Endpoints |
|-----------|-----------|
| **Auth** | `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password` |
| **Chat** | `POST /chat/chat`, `GET/POST /chat/sessions`, `GET /chat/sessions/{id}/messages` |
| **Upload** | `POST /upload`, `GET /upload/allowed-types` |
| **Health** | `GET /health` |

---

## 🔐 Autenticação

```bash
# Login
curl -X POST http://localhost:3001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","password":"senha123"}'

# Usar token
curl -H "Authorization: Bearer $TOKEN" http://localhost:3001/api/chat/sessions
```

---

## 💬 Chat com RAG

```bash
# Enviar mensagem (usa RAG automaticamente)
curl -X POST http://localhost:3001/api/chat/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content": "Analise este documento", "session_id": "uuid-opcional"}'
```

**Resposta em Markdown:**
```json
{
  "message": {
    "content": "**Análise** do documento [Documento: arquivo.pdf]...\n\n| Item | Valor |\n|------|-------|\n| A | B |"
  }
}
```

---

## 📎 Upload com RAG

```bash
curl -X POST http://localhost:3001/api/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@documento.pdf" \
  -F "session_id=uuid-da-sessao"
```

**Processamento automático:**
1. Extração de texto (PDF, DOCX, OCR em imagens)
2. Chunking semântico (500 tokens + overlap)
3. Embeddings via Ollama (qwen3-embedding:0.6b)
4. Salvamento no MySQL (JSON)
5. Busca por similaridade cosseno no chat

---

## 🏗️ Workspaces

```
/app/workspaces/user_{id}/
├── AGENT.md              # Perfil do agente (estilo OpenClaw)
└── media/
    ├── uploads/          # Arquivos originais
    ├── processed/        # Textos extraídos
    └── embeddings/       # Cache embeddings (futuro)
```

---

## ⚙️ Configurações Principais (.env)

```ini
# NVIDIA NIM (Chat)
NVIDIA_NIM_API_KEY=nvapi-xxx
NVIDIA_NIM_CHAT_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b
NVIDIA_NIM_TIMEOUT=120
NVIDIA_NIM_MAX_RETRIES=3

# Ollama (Embeddings locais)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_EMBEDDING_MODEL=qwen3-embedding:0.6b
RAG_EMBEDDING_PROVIDER=ollama

# RAG
RAG_ENABLED=true
RAG_TOP_K=5
RAG_CHUNK_SIZE=500
RAG_CHUNK_OVERLAP=50

# JWT
JWT_SECRET=chave-forte-32-chars-minimo
JWT_EXPIRE_MINUTES=10080

# Upload
MAX_FILE_SIZE=10485760  # 10MB
```

---

## 🐛 Troubleshooting Rápido

| Problema | Solução |
|----------|---------|
| Resposta truncada | `max_tokens=8192` já configurado |
| Ollama connection refused | `ollama serve` rodando? Porta 11434? |
| NIM 404 embeddings | Use Ollama local (`RAG_EMBEDDING_PROVIDER=ollama`) |
| Permission denied uploads | `sudo chown -R 999:999 /tmp/sintonia-uploads` |
| Token expirado | Re-fazer login (padrão 7 dias) |
| MySQL connection failed | Verifique `DATABASE_URL` e se MySQL roda |

---

## 📊 Monitoramento

```bash
# Logs da aplicação
docker-compose logs -f sintonia-api

# Logs de chat (JSON)
cat /tmp/sintonia-chat-logs/session_<uuid>.json

# Health check
curl http://localhost:3001/health
```

---

## 📚 Documentos Detalhados

| Doc | Descrição |
|-----|-----------|
| [01-visao-geral.md](01-visao-geral.md) | Arquitetura, stack, funcionalidades |
| [02-instalacao-configuracao.md](02-instalacao-configuracao.md) | Docker, Local, .env, Docker Compose |
| [03-api-reference.md](03-api-reference.md) | Todos endpoints com exemplos |
| [04-rag-sistema.md](04-rag-sistema.md) | Pipeline RAG, chunking, embeddings, fallback |
| [05-workspaces.md](05-workspaces.md) | Estrutura workspaces, AGENT.md, isolamento |
| [06-troubleshooting.md](06-troubleshooting.md) | Erros comuns, logs, debug |

---

## 🔗 Links Úteis

- **Swagger UI (dev):** http://localhost:3001/docs
- **ReDoc (dev):** http://localhost:3001/redoc
- **Postman Collection:** `postman_collection.json`
- **Repositório:** https://github.com/seu-usuario/sintonia-ai-server

---

## 📝 Licença

Proprietary - LEF Tecnologia