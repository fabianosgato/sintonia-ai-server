# Troubleshooting e FAQ

## 🚨 Problemas Comuns

---

## 🔴 Erros de Conexão

### `Can't connect to MySQL server`

**Sintomas:**
```
sqlalchemy.exc.OperationalError: (2003, "Can't connect to MySQL server on 'localhost'")
```

**Diagnóstico:**
```bash
# Verificar se MySQL está rodando
systemctl status mysql
# ou Docker
docker ps | grep mysql

# Testar conexão
mysql -u sintonia -p -h localhost sintonia_db
```

**Soluções:**
1. Verifique `DATABASE_URL` no `.env`
2. Confirme MySQL rodando na porta 3306
3. Verifique credenciais e permissões do usuário
4. No Docker: use `host.docker.internal` (Mac/Windows) ou IP do host (Linux)

---

### `Ollama connection refused`

**Sintomas:**
```
httpx.ConnectError: [Errno 111] Connection refused
```

**Diagnóstico:**
```bash
# Verificar se Ollama roda
curl http://localhost:11434/api/tags

# Verificar processo
ps aux | grep ollama
```

**Soluções:**
```bash
# Iniciar Ollama
ollama serve

# Verificar modelo
ollama pull qwen3-embedding:0.6b

# No Docker: network_mode: host permite localhost
# Ou use host.docker.internal (Mac/Windows)
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

---

### `NIM 404 embeddings endpoint`

**Sintomas:**
```
NIM API error 404: 404 page not found
POST https://integrate.api.nvidia.com/v1/embeddings
```

**Causa:** Endpoint `/embeddings` **não existe** na API NIM pública.

**Solução:** Use **Ollama local** para embeddings:
```ini
RAG_EMBEDDING_PROVIDER=ollama
OLLAMA_EMBEDDING_MODEL=qwen3-embedding:0.6b
```

---

## 🟡 Erros de Truncamento

### Resposta Cortada (Truncated)

**Sintomas:** Resposta do LLM cortada no meio.

**Logs indicativos:**
```
NIM finish_reason: length  (esperado: "stop")
```

**Solução Implementada:**
```python
# Aumentado max_tokens para 8192
result = await nvidia_nim_client.chat_completions(
    messages=messages,
    max_tokens=8192  # Era 4096
)
```

**Logs de Monitoramento:**
```python
if finish_reason != "stop":
    logger.warning(f"NIM finish_reason={finish_reason}, content_len={len(content)}")
```

---

## 🟡 Erros de Upload

### `Permission denied: /tmp/sintonia-uploads/...`

**Sintomas:**
```
PermissionError: [Errno 13] Permission denied: '/tmp/sintonia-uploads/...'
```

**Causa:** Container roda como `appuser` (uid=999), diretório pertence a root.

**Solução:**
```bash
# No host
sudo chown -R 999:999 /tmp/sintonia-uploads

# Ou no Dockerfile (já corrigido):
RUN mkdir -p /tmp/sintonia-uploads && chown -R appuser:appuser /tmp/sintonia-uploads
```

---

### `Arquivo muito grande`

**Sintomas:**
```
413 Request Entity Too Large
# ou
{"detail": "Arquivo muito grande (máx. 10MB)"}
```

**Configuração:**
```ini
# .env
MAX_FILE_SIZE=10485760  # 10MB (padrão)

# Nginx (se usado):
client_max_body_size 20M;
```

---

## 🟡 Erros de Autenticação

### `Not authenticated` / `401`

**Sintomas:**
```json
{"detail": "Not authenticated"}
```

**Causas:**
1. Token expirado (padrão 7 dias)
2. Token malformado
3. Header `Authorization` ausente ou mal formatado

**Verificação:**
```bash
# Testar token
curl -H "Authorization: Bearer $TOKEN" http://localhost:3001/api/auth/me
```

**Solução:** Re-fazer login para obter novo token.

---

### `Credenciais inválidas` / `401` no Login

**Sintomas:**
```json
{"detail": "Credenciais inválidas"}
```

**Causas:**
1. Email incorreto
2. Senha incorreta
3. Usuário não existe

**Verificação:**
```bash
# Testar login
curl -X POST http://localhost:3001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","password":"senha123"}'
```

---

## 🟡 Erros de Banco de Dados

### `Duplicate key name 'ix_document_chunks_user_id'`

**Sintomas:**
```
sqlalchemy.exc.OperationalError: (1061, "Duplicate key name 'ix_document_chunks_user_id'")
```

**Causa:** Índice duplicado definido tanto no model quanto no `__table_args__`.

**Correção (já aplicada):**
```python
# Removido __table_args__ duplicado em models.py
# ForeignKey já cria índice automaticamente
user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
```

---

### `Table 'messages' doesn't exist`

**Sintomas:**
```
sqlalchemy.exc.OperationalError: (1146, "Table 'sintonia_db.messages' doesn't exist")
```

**Solução:**
```bash
alembic upgrade head
```

---

## 🟢 Performance Issues

### Resposta Lenta (>10s)

**Possíveis Causas:**
1. **Ollama lento** - Primeira requisição carrega modelo na RAM
2. **NIM API lento** - Latência de rede para `integrate.api.nvidia.com`
3. **Muitos chunks** - Busca similaridade em muitos chunks

**Otimizações:**
```ini
# .env - Ajustar timeouts
NVIDIA_NIM_TIMEOUT=120
OLLAMA_TIMEOUT=60
NVIDIA_NIM_MAX_RETRIES=3

# Reduzir chunks processados
RAG_TOP_K=3
RAG_CHUNK_SIZE=500
```

### Primeira Requisição Lenta (Ollama)

**Causa:** Modelo carregado na primeira requisição (cold start).

**Solução:** Warmup no startup
```python
# Em app/main.py lifespan
@app.on_event("startup")
async def warmup_ollama():
    await ollama_client.create_embeddings(["warmup"])
```

---

## 🔵 Docker Issues

### `Port 3001 already in use`

```bash
# Verificar
lsof -i :3001

# Matar processo
kill -9 <PID>

# Ou mudar porta no .env
PORT=3002
```

---

### `No space left on device`

```bash
# Verificar espaço
df -h

# Limpar Docker
docker system prune -a --volumes

# Limpar logs
docker system prune --filter "until=24h"
```

---

### Container reiniciando (Restart Loop)

```bash
# Ver logs
docker-compose logs -f sintonia-api

# Causas comuns:
# 1. Erro de import (SyntaxError)
# 2. Variável de ambiente obrigatória ausente
# 3. Banco não acessível
```

---

## 🔵 Ollama Issues

### Modelo não encontrado

```bash
# Erro: model 'qwen3-embedding:0.6b' not found
ollama pull qwen3-embedding:0.6b

# Verificar modelos instalados
ollama list
```

### Memória insuficiente

```bash
# qwen3-embedding:0.6b precisa ~1.5GB RAM
# Verificar
free -h

# Se swap necessário
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

---

## 📋 Checklist de Diagnóstico

### Antes de Reportar Bug

- [ ] Verificou logs: `docker-compose logs -f sintonia-api`
- [ ] Testou health check: `curl http://localhost:3001/health`
- [ ] Verificou variáveis `.env` carregadas
- [ ] Testou Ollama: `curl http://localhost:11434/api/tags`
- [ ] Testou NIM: `curl -H "Authorization: Bearer $KEY" https://integrate.api.nvidia.com/v1/models`
- [ ] Verificou banco: `docker exec sintonia-api python3 -c "from app.database import engine; from sqlalchemy import text; import asyncio; asyncio.run(check())"`
- [ ] Verificou logs de erro: `docker-compose logs sintonia-api | grep -i error`

---

## 📞 Contato e Suporte

| Canal | Descrição |
|-------|-----------|
| **Issues GitHub** | Bugs e feature requests |
| **Logs** | `docker-compose logs -f sintonia-api` |
| **Health Check** | `GET /health` |
| **Métricas** | Logs JSON em `/tmp/sintonia-chat-logs/` |

---

## 📚 Links Úteis

| Recurso | Link |
|---------|------|
| FastAPI Docs | https://fastapi.tiangolo.com |
| SQLAlchemy 2.0 | https://docs.sqlalchemy.org |
| NVIDIA NIM Docs | https://docs.nvidia.com/nim |
| Ollama Docs | https://ollama.com/docs |
| Alembic Migrations | https://alembic.sqlalchemy.org |
| Pydantic v2 | https://docs.pydantic.dev |