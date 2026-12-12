# Instalação e Configuração

## 📋 Pré-requisitos

- **Python 3.12+**
- **MySQL 8.0+**
- **Docker + Docker Compose** (recomendado)
- **Ollama** (para embeddings locais)
- **NVIDIA NIM API Key** (para chat completions)

---

## 🐳 Instalação com Docker (Recomendado)

### 1. Clone o repositório

```bash
git clone https://github.com/seu-usuario/sintonia-ai-server.git
cd sintonia-ai-server
```

### 2. Configure as variáveis de ambiente

```bash
cp .env.example .env
# Edite .env com suas credenciais
```

### 3. Suba os containers

```bash
docker-compose up -d --build
```

### 4. Verifique se está rodando

```bash
curl http://localhost:3001/health
# {"status":"ok","database":"connected"}
```

---

## ⚙️ Variáveis de Ambiente (.env)

```ini
# ===========================================
# DATABASE
# ===========================================
DATABASE_URL=mysql+asyncmy://user:password@localhost:3306/sintonia_db

# ===========================================
# NVIDIA NIM (Chat Completions)
# ===========================================
NVIDIA_NIM_API_KEY=sua-api-key-aqui
NVIDIA_NIM_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_NIM_CHAT_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b
NVIDIA_NIM_TIMEOUT=120
NVIDIA_NIM_MAX_RETRIES=3

# ===========================================
# OLLAMA (Embeddings Locais)
# ===========================================
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_EMBEDDING_MODEL=qwen3-embedding:0.6b
OLLAMA_TIMEOUT=60

# ===========================================
# RAG CONFIGURATION
# ===========================================
RAG_ENABLED=true
RAG_EMBEDDING_PROVIDER=ollama
RAG_TOP_K=5
RAG_CHUNK_SIZE=500
RAG_CHUNK_OVERLAP=50

# ===========================================
# JWT AUTHENTICATION
# ===========================================
JWT_SECRET=gere-uma-chave-forte-com-pelo-menos-32-caracteres
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=10080  # 7 dias

# ===========================================
# SERVER
# ===========================================
HOST=0.0.0.0
PORT=3001
ENVIRONMENT=development

# CORS Origins (separados por vírgula)
CORS_ORIGINS=https://sintonia-ai.lef-tecnologia.com.br,http://localhost:5173

# ===========================================
# FILE UPLOAD
# ===========================================
UPLOAD_DIR=/tmp/sintonia-uploads
MAX_FILE_SIZE=10485760  # 10MB
```

---

## 🔧 Instalação Local (Sem Docker)

### 1. Instale dependências do sistema

```bash
# Ubuntu/Debian
sudo apt-get update && sudo apt-get install -y \
    mysql-server \
    tesseract-ocr \
    tesseract-ocr-por \
    poppler-utils \
    python3.12-venv

# macOS
brew install mysql tesseract tesseract-lang poppler
```

### 2. Crie ambiente virtual

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure banco de dados

```bash
# Crie database e usuário
mysql -u root -p -e "
CREATE DATABASE sintonia_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'sintonia'@'localhost' IDENTIFIED BY 'senha_forte';
GRANT ALL PRIVILEGES ON sintonia_db.* TO 'sintonia'@'localhost';
FLUSH PRIVILEGES;"
```

### 4. Rode migrações

```bash
alembic upgrade head
```

### 5. Inicie Ollama (para embeddings)

```bash
# Instale Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Baixe modelo de embedding
ollama pull qwen3-embedding:0.6b

# Inicie servidor
ollama serve
```

### 6. Rode a aplicação

```bash
uvicorn app.main:app --host 0.0.0.0 --port 3001 --reload
```

---

## 🐋 Docker Compose (Produção)

```yaml
# docker-compose.yml
version: "3.8"

services:
  sintonia-api:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: sintonia-api
    network_mode: host
    env_file:
      - .env
    volumes:
      - ./app:/app/app
      - /tmp/sintonia-uploads:/tmp/sintonia-uploads
    restart: unless-stopped
    # Para GPU com NVIDIA NIM local:
    # deploy:
    #   resources:
    #     reservations:
    #       devices:
    #         - driver: nvidia
    #           count: 1
    #           capabilities: [gpu]
```

---

## 🔐 Configuração NVIDIA NIM

### Opção 1: NVIDIA NIM Cloud (Recomendado)

1. Crie conta em [build.nvidia.com](https://build.nvidia.com)
2. Gere API Key em [Settings > API Keys](https://build.nvidia.com/settings)
3. Adicione no `.env`:
   ```ini
   NVIDIA_NIM_API_KEY=nvapi-xxxxxxxxxxxx
   NVIDIA_NIM_BASE_URL=https://integrate.api.nvidia.com/v1
   NVIDIA_NIM_CHAT_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b
   ```

### Opção 2: NIM Local (GPU Necessária)

```bash
# Requer GPU NVIDIA com 24GB+ VRAM
docker run -d --name nemotron \
  --gpus all \
  -p 8000:8000 \
  -e NGC_API_KEY=$NGC_API_KEY \
  nvcr.io/nim/nvidia/nemotron-3-5-super-vl-120b-a12b:latest
```

Configure no `.env`:
```ini
NVIDIA_NIM_BASE_URL=http://localhost:8000/v1
NVIDIA_NIM_API_KEY=local
```

---

## 🦙 Configuração Ollama (Embeddings)

```bash
# Instalação
curl -fsSL https://ollama.com/install.sh | sh

# Modelo recomendado (1024 dims, 595M params)
ollama pull qwen3-embedding:0.6b

# Verificar
ollama list
ollama run qwen3-embedding:0.6b "teste de embedding"
```

Configuração no `.env`:
```ini
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_EMBEDDING_MODEL=qwen3-embedding:0.6b
OLLAMA_TIMEOUT=60
RAG_EMBEDDING_PROVIDER=ollama
```

---

## 🗄️ Banco de Dados

### Migrações

```bash
# Criar nova migração
alembic revision --autogenerate -m "descrição da mudança"

# Aplicar migrações
alembic upgrade head

# Ver histórico
alembic history --verbose

# Rollback
alembic downgrade -1
```

### Schema Principal

```sql
-- Usuários
users (id, email, password_hash, name, workspace_name, agent_id, role, created_at, updated_at)

-- Sessões de Chat
chat_sessions (id, user_id, title, created_at, updated_at)

-- Mensagens
messages (id, session_id, user_id, role, content, created_at)

-- Chunks RAG
document_chunks (id, session_id, user_id, document_name, chunk_index, content, embedding[JSON], token_count, created_at)
```

---

## 🔍 Verificação de Instalação

```bash
# Health check
curl http://localhost:3001/health
# {"status":"ok","database":"connected"}

# Testar Ollama
curl http://localhost:11434/api/tags

# Testar NVIDIA NIM
curl -H "Authorization: Bearer $NVIDIA_NIM_API_KEY" \
  https://integrate.api.nvidia.com/v1/models

# Testar API
curl -X POST http://localhost:3001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@teste.com","password":"senha123"}'
```

---

## 🐛 Troubleshooting

| Problema | Solução |
|----------|---------|
| `Can't connect to MySQL` | Verifique `DATABASE_URL`, se MySQL está rodando e credenciais |
| `Ollama connection refused` | `ollama serve` rodando? Porta 11434 aberta? |
| `NIM 404 embeddings` | Endpoint `/embeddings` não existe no NIM. Use Ollama para embeddings. |
| `Truncamento resposta` | Aumente `max_tokens=8192` no cliente NIM |
| `Permission denied uploads` | `sudo chown -R 999:999 /tmp/sintonia-uploads` |
| `JWT expired` | Aumente `JWT_EXPIRE_MINUTES` ou faça login novamente |

---

## 📝 Próximos Passos

1. Configure variáveis no `.env`
2. Rode `docker-compose up -d`
2. Teste endpoints com Postman Collection
3. Configure frontend para consumir API
4. Configure logs/monitoring (opcional)