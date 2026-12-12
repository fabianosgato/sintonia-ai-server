# Referência da API

## Base URL

```
Produção: https://sintonia-api.lef-tecnologia.com.br
Local:    http://localhost:3001
```

---

## 🔐 Autenticação

Todas as rotas (exceto `/health` e `/auth/login`) requerem **Bearer Token JWT** no header:

```
Authorization: Bearer {{access_token}}
Content-Type: application/json
```

### Obter Token

```bash
POST /api/auth/login
Content-Type: application/json

{
  "email": "usuario@exemplo.com",
  "password": "senha123"
}
```

**Resposta:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "usuario@exemplo.com",
    "name": "Nome",
    "workspace_name": "workspace",
    "agent_id": "meu-agente",
    "role": "user",
    "created_at": "2024-01-01T00:00:00"
  }
}
```

---

## 💬 Chat

### Enviar Mensagem

```http
POST /api/chat/chat
Authorization: Bearer {{access_token}}
Content-Type: application/json

{
  "content": "Sua mensagem aqui",
  "session_id": "uuid-opcional"
}
```

**Resposta:**
```json
{
  "session_id": "uuid-da-sessao",
  "message": {
    "id": 0,
    "session_id": "uuid-da-sessao",
    "role": "assistant",
    "content": "**Resposta em Markdown** com **negrito**, *itálico*, `código`, tabelas, etc.",
    "created_at": null
  }
}
```

> **Nota:** Se `session_id` não for enviado, cria nova sessão automaticamente.

---

### Listar Sessões

```http
GET /api/chat/sessions
Authorization: Bearer {{access_token}}
```

**Resposta:**
```json
{
  "sessions": [
    {
      "id": "uuid",
      "title": "Título da conversa",
      "created_at": "2024-01-01T00:00:00",
      "updated_at": "2024-01-01T00:00:00",
      "last_message": "Última mensagem..."
    }
  ]
}
```

---

### Criar Sessão

```http
POST /api/chat/sessions
Authorization: Bearer {{access_token}}
Content-Type: application/json

{}
```

---

### Obter Sessão

```http
GET /api/chat/sessions/{session_id}
Authorization: Bearer {{access_token}}
```

---

### Histórico de Mensagens

```http
GET /api/chat/sessions/{session_id}/messages
Authorization: Bearer {{access_token}}
```

**Resposta:**
```json
{
  "messages": [
    {
      "id": 1,
      "session_id": "uuid",
      "role": "user",
      "content": "Mensagem do usuário",
      "created_at": "2024-01-01T00:00:00"
    },
    {
      "id": 2,
      "session_id": "uuid",
      "role": "assistant",
      "content": "**Resposta em Markdown**",
      "created_at": "2024-01-01T00:00:01"
    }
  ]
}
```

---

### Excluir Sessão

```http
DELETE /api/chat/sessions/{session_id}
Authorization: Bearer {{access_token}}
```

---

## 📎 Upload de Arquivos

### Tipos Permitidos

```http
GET /api/upload/allowed-types
Authorization: Bearer {{access_token}}
```

**Resposta:**
```json
{
  "mime_types": [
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
    "image/tiff"
  ],
  "extensions": [".pdf", ".docx", ".doc", ".txt", ".md", ".csv", ".json", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff"],
  "max_size": 10485760
}
```

---

### Upload de Arquivo

```http
POST /api/upload
Authorization: Bearer {{access_token}}
Content-Type: multipart/form-data

file: (arquivo)
session_id: (opcional) uuid-da-sessao
```

**Resposta:**
```json
{
  "success": true,
  "file_name": "documento.pdf",
  "mime_type": "application/pdf",
  "size": 102400,
  "extracted_chars": 5000,
  "chunks_created": 3,
  "session_id": "uuid-da-sessao",
  "message": {
    "id": 0,
    "session_id": "uuid",
    "role": "assistant",
    "content": "**Resposta em Markdown** analisando o documento... [Documento: arquivo.pdf]",
    "created_at": null
  }
}
```

**Tipos suportados:**
- PDF (PyPDF)
- DOCX/DOC (Mammoth)
- Imagens com OCR (Tesseract - PT)
- TXT, MD, CSV, JSON

---

## 👤 Autenticação

### Me (Usuário Atual)

```http
GET /api/auth/me
Authorization: Bearer {{access_token}}
```

---

### Registrar Usuário (Admin)

```http
POST /api/auth/register
Authorization: Bearer {{admin_token}}
Content-Type: application/json

{
  "email": "novo@exemplo.com",
  "password": "senha123",
  "name": "Novo Usuário",
  "workspace_name": "meu-workspace",
  "agent_id": "meu-agente",
  "role": "user"
}
```

---

### Alterar Senha

```http
POST /api/auth/change-password
Authorization: Bearer {{access_token}}
Content-Type: application/json

{
  "current_password": "senhaAtual",
  "new_password": "novaSenha123"
}
```

---

## 🏥 Health Check

```http
GET /health
```

**Resposta:**
```json
{
  "status": "ok",
  "database": "connected"
}
```

---

## 📊 Códigos de Status

| Código | Descrição |
|--------|-----------|
| 200 | Sucesso |
| 201 | Criado |
| 400 | Erro de validação / Regra de negócio |
| 401 | Não autenticado / Token inválido |
| 403 | Acesso negado |
| 404 | Não encontrado |
| 409 | Conflito (ex: email já existe) |
| 422 | Erro de validação Pydantic |
| 500 | Erro interno do servidor |

---

## 📝 Formato de Respostas

### Sucesso
```json
{
  "data": {},
  "message": "Opcional"
}
```

### Erro
```json
{
  "detail": "Descrição do erro",
  "errors": []  // Opcional: detalhes de validação
}
```

---

## 📝 Rate Limiting

Não implementado atualmente. Recomenda-se configurar no proxy reverso (Nginx/Cloudflare).

---

## 🔒 Segurança

- **HTTPS** obrigatório em produção
- **JWT** com expiração (padrão 7 dias)
- **Bcrypt** para hash de senhas
- **CORS** configurável via `CORS_ORIGINS`
- **Rate limiting** recomendado no proxy reverso

---

## 📝 Exemplos de Uso

### Fluxo Completo

```bash
# 1. Login
TOKEN=$(curl -s -X POST http://localhost:3001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","password":"senha123"}' | jq -r .access_token)

# 2. Criar sessão
SESSION=$(curl -s -X POST http://localhost:3001/api/chat/sessions \
  -H "Authorization: Bearer $TOKEN" | jq -r .id)

# 3. Enviar mensagem
curl -X POST http://localhost:3001/api/chat/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"content\":\"Olá!\", \"session_id\":\"$SESSION\"}"

# 3b. Upload arquivo
curl -X POST http://localhost:3001/api/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@documento.pdf" \
  -F "session_id=$SESSION"
```

---

## 📝 Resposta Markdown

Todas as respostas de chat/upload retornam **Markdown completo**:

```markdown
# Título

**Negrito** | *Itálico* | `código`

| Coluna 1 | Coluna 2 |
|----------|----------|
| A | B |

- Item 1
- Item 2

```python
print("Olá")
```

[Documento: arquivo.pdf]
```

---

## 🔗 Links Úteis

- **Swagger UI:** `http://localhost:3001/docs` (dev only)
- **ReDoc:** `http://localhost:3001/redoc` (dev only)
- **Postman Collection:** `postman_collection.json`
- **Repositório:** https://github.com/seu-usuario/sintonia-ai-server