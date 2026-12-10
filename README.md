# Sintonia AI Server

Backend API para o **Sintonia AI** - Portal familiar para agentes OpenClaw.

## 📋 Visão Geral

Este projeto é uma API REST desenvolvida em **FastAPI** que atua como gateway entre o frontend React (**sintonia-ai**) e a **API do OpenClaw**. O servidor gerencia autenticação, sessões de chat, histórico de mensagens, upload de arquivos com extração de texto e comunicação com agentes OpenClaw.

---

## 🏗️ Arquitetura

```
┌─────────────┐     HTTPS      ┌──────────────────┐     HTTP/REST     ┌─────────────┐
│  Frontend   │ ◄─────────────► │  Sintonia AI     │ ◄──────────────►  │  OpenClaw   │
│  (React)    │                 │  Server (FastAPI)│                   │  Gateway    │
└─────────────┘                 └──────────────────┘                   └─────────────┘
                                        │
                                        ▼
                               ┌──────────────────┐
                               │   MySQL Database │
                               │  (AsyncMy +      │
                               │   SQLAlchemy)    │
                               └──────────────────┘
```

---

## ✨ Funcionalidades

### 🔐 Autenticação & Autorização
- **JWT Bearer Tokens** com expiração configurável
- **Bcrypt** para hash de senhas
- Roles: `USER` e `ADMIN`
- Registro restrito a admins
- Middleware de proteção de rotas

### 💬 Chat com OpenClaw
- Criação e listagem de sessões de chat
- Envio de mensagens para agentes OpenClaw via `/v1/chat/completions`
- Histórico persistido no banco local
- Suporte a múltiplos agentes por usuário (`agent_id`)
- Streaming desabilitado (request/response simples)

### 📎 Upload de Arquivos
- **Tipos suportados**: PDF, DOCX, DOC, TXT, MD, CSV, JSON, PNG, JPG, GIF, WebP, BMP, TIFF
- **Extração de texto**:
  - PDF: `pypdf`
  - DOCX/DOC: `mammoth`
  - Imagens: OCR via `pytesseract` (português)
  - Arquivos de texto: leitura direta
- Limite de tamanho: **10MB** (configurável)
- Envio do conteúdo extraído como contexto para o OpenClaw

### 🗄️ Persistência
- **MySQL** com driver assíncrono `asyncmy`
- **SQLAlchemy 2.0** (async)
- **Alembic** para migrações
- Tabelas: `users`, `chat_sessions`, `messages`

### 🐳 Deploy & DevOps
- **Docker Multi-stage Build** (builder + production)
- **Docker Compose** para desenvolvimento/produção
- Usuário não-root no container
- Health check endpoint (`/health`)

---

## 🚀 Início Rápido

### Pré-requisitos
- **Python 3.12+**
- **MySQL 8.0+**
- **OpenClaw Gateway** rodando (padrão: `ws://127.0.0.1:18789`)
- **Tesseract OCR** (para extração de imagens): `tesseract-ocr` + `tesseract-ocr-por`

### 1. Clone e configure
```bash
git clone https://github.com/fabianosgato/sintonia-ai-server
cd sintonia-ai-server

# Copie e edite as variáveis de ambiente
cp .env.example .env
# Edite .env com suas configurações
```

### 2. Variáveis de Ambiente (`.env`)
```ini
# Database
DATABASE_URL=mysql+asyncmy://user:pass@host:3306/dbname

# OpenClaw Gateway
OPENCLAW_WS_URL=ws://127.0.0.1:18789
OPENCLAW_TOKEN=seu-token-openclew
OPENCLAW_DEFAULT_AGENT_ID=lora-assistent

# JWT
JWT_SECRET=gere-um-seguro-forte-com-pelo-menos-32-chars
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=10080  # 7 dias

# Server
HOST=0.0.0.0
PORT=3001
ENVIRONMENT=development

# CORS (origins do frontend React)
CORS_ORIGINS=https://sintonia-ai.lef-tecnologia.com.br,http://localhost:5173

# Upload
UPLOAD_DIR=/tmp/sintonia-uploads
MAX_FILE_SIZE=10485760  # 10MB
```

### 3. Execute com Docker (Recomendado)
```bash
# Desenvolvimento
docker-compose up -d --build

# Produção
docker-compose -f docker-compose.yml up -d --build
```

### 4. Execute Localmente (Desenvolvimento)
```bash
# Crie virtualenv
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Instale dependências
pip install -r requirements.txt

# Rode migrações
alembic upgrade head

# Inicie servidor
uvicorn app.main:app --host 0.0.0.0 --port 3001 --reload
```

---

## 📚 API Endpoints

### Autenticação
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `POST` | `/api/auth/login` | Login (retorna JWT) |
| `GET` | `/api/auth/me` | Usuário logado |
| `POST` | `/api/auth/register` | Registrar usuário (admin only) |

### Chat
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/api/chat/sessions` | Listar sessões do usuário |
| `POST` | `/api/chat/sessions` | Criar nova sessão |
| `GET` | `/api/chat/sessions/{id}` | Obter sessão |
| `GET` | `/api/chat/sessions/{id}/messages` | Histórico de mensagens |
| `POST` | `/api/chat/chat` | Enviar mensagem (cria sessão se não informada) |
| `DELETE` | `/api/chat/sessions/{id}` | Deletar sessão |

### Upload
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/api/upload/allowed-types` | Tipos MIME/extensões permitidos |
| `POST` | `/api/upload` | Upload de arquivo + extração + envio ao OpenClaw |

### Sistema
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/health` | Health check |
| `GET` | `/docs` | Swagger UI (dev only) |
| `GET` | `/redoc` | ReDoc (dev only) |

---

## 📦 Exemplos de Uso

### Login
```bash
curl -X POST "http://localhost:3001/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "senha123"}'
```

### Enviar Mensagem
```bash
curl -X POST "http://localhost:3001/api/chat/chat" \
  -H "Authorization: Bearer SEU_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content": "Olá, como você pode me ajudar?", "session_id": "uuid-opcional"}'
```

### Upload de Arquivo
```bash
curl -X POST "http://localhost:3001/api/upload" \
  -H "Authorization: Bearer SEU_JWT_TOKEN" \
  -F "file=@documento.pdf" \
  -F "session_id=uuid-opcional"
```

---

## 🗂️ Estrutura do Projeto

```
sintonia-ai-server/
├── .env.example          # Template de variáveis de ambiente
├── .gitignore
├── alembic.ini           # Configuração Alembic
├── docker-compose.yml    # Orquestração Docker
├── Dockerfile            # Multi-stage build
├── requirements.txt      # Dependências Python
├── start.sh              # Script de inicialização
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/         # Migrações SQL
└── app/
    ├── __init__.py
    ├── main.py           # Entry point FastAPI
    ├── config.py         # Settings (Pydantic)
    ├── database.py       # DB engine & session
    ├── models.py         # SQLAlchemy Models
    ├── schemas.py        # Pydantic Schemas
    ├── utils.py          # Factory FastAPI + CORS
    ├── auth/
    │   ├── __init__.py
    │   ├── security.py   # JWT, Bcrypt
    │   └── dependencies.py  # get_current_user
    ├── routers/
    │   ├── __init__.py
    │   ├── auth.py       # /auth endpoints
    │   ├── chat.py       # /chat endpoints
    │   └── upload.py     # /upload endpoints
    └── services/
        ├── __init__.py
        ├── openclaw.py   # Cliente HTTP OpenClaw
        └── extract_text.py  # Extração de arquivos
```

---

## 🔧 Configuração Avançada

### OpenClaw Client (`app/services/openclaw.py`)
O cliente converte `OPENCLAW_WS_URL` (ws://) para HTTP e usa o endpoint `/v1/chat/completions` com formato OpenAI-compatible:

```python
model = f"openclaw/{agent_id}"  # ex: openclaw/lora-assistent
```

### CORS
Configure `CORS_ORIGINS` no `.env` com as URLs do seu frontend React:
```ini
CORS_ORIGINS=https://sintonia-ai.lef-tecnologia.com.br,http://localhost:5173
```

### Banco de Dados
Connection pool configurado em `app/database.py`:
```python
pool_pre_ping=True
pool_recycle=3600
```

---

## 🧪 Testes

```bash
# Instale dependências de teste
pip install pytest pytest-asyncio httpx

# Rode testes
pytest -v
```

---

## 📝 Licença

Este projeto está sob a licença **MIT**. Veja [LICENSE](LICENSE) para detalhes.

---

## 🤝 Contribuição

1. Fork o projeto
2. Crie branch: `git checkout -b feature/nova-funcionalidade`
3. Commit: `git commit -m 'feat: descrição da feature'`
4. Push: `git push origin feature/nova-funcionalidade`
5. Abra Pull Request

---

## 📞 Suporte

- **Issues**: [GitHub Issues](https://github.com/fabianosgato/sintonia-ai-server/issues)
- **Email**: fabiano@lef-tecnologia.com.br

---

## 🔗 Links Relacionados

- **Frontend React**: [sintonia-ai](https://github.com/fabianosgato/sintonia-ai)
- **OpenClaw**: [Documentação OpenClaw](https://github.com/OpenClaw/OpenClaw)
- **FastAPI**: https://fastapi.tiangolo.com
- **SQLAlchemy**: https://www.sqlalchemy.org

---

**Desenvolvido com ❤️ pela equipe LEF Tecnologia**