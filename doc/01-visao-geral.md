# Visão Geral do Projeto

## Sintonia AI Server

Backend API desenvolvido em **FastAPI** para o **Sintonia AI** - Portal familiar para agentes OpenClaw/NVIDIA NIM.

### 🎯 Objetivo

Fornecer uma API robusta para comunicação entre o frontend React (Sintonia AI) e modelos de linguagem via **NVIDIA NIM**, com suporte a:
- Chat com histórico e contexto (RAG)
- Upload e processamento de arquivos
- Autenticação JWT
- Workspaces isolados por usuário

---

### 🏗️ Arquitetura Geral

```
┌─────────────────┐     HTTPS      ┌──────────────────┐     HTTP/REST     ┌─────────────┐
│   Frontend      │ ◄─────────────► │  Sintonia AI     │ ◄──────────────►  │  NVIDIA     │
│   (React)       │                 │  Server (FastAPI)│                   │  NIM        │
└─────────────────┘                 └──────────────────┘                   └─────────────┘
                                           │
                                           ▼
                                  ┌──────────────────┐
                                  │   MySQL Database │
                                  │   (AsyncMy)      │
                                  └──────────────────┘
```

---

### 🔑 Componentes Principais

| Componente | Tecnologia | Descrição |
|------------|------------|-----------|
| **API Framework** | FastAPI | API REST assíncrona, validação automática |
| **Database** | MySQL + AsyncMy | Persistência assíncrona |
| **ORM** | SQLAlchemy 2.0 | Mapeamento objeto-relacional |
| **Migrations** | Alembic | Versionamento de schema |
| **Auth** | JWT + Bcrypt | Autenticação stateless |
| **LLM Provider** | NVIDIA NIM | Chat completions via API OpenAI-compatible |
| **Embeddings** | Ollama (qwen3-embedding:0.6b) | Embeddings locais para RAG |
| **File Processing** | PyPDF, Mammoth, Tesseract | Extração de texto (PDF, DOCX, imagens) |
| **RAG** | Custom + Cosine Similarity | Retrieval-Augmented Generation |

---

### 🚀 Funcionalidades Principais

| Funcionalidade | Descrição |
|----------------|-----------|
| **Chat RAG** | Chat com histórico + Retrieval-Augmented Generation |
| **Fallback RAG** | Busca em outras sessões do mesmo usuário se não encontrar na atual |
| **Upload de Arquivos** | PDF, DOCX, DOC, TXT, MD, CSV, JSON, Imagens (OCR) |
| **Processamento RAG** | Chunking semântico + Embeddings + Busca por similaridade |
| **Autenticação** | JWT Bearer Token + Bcrypt |
| **Workspaces** | Isolamento por usuário com AGENT.md estilo OpenClaw |
| **Logs de Auditoria** | Logs JSON estruturados por sessão + global |

---

### 📦 Stack Tecnológica

```txt
Python 3.12+
FastAPI 0.115+
SQLAlchemy 2.0+
MySQL 8.0+ (AsyncMy)
Alembic 1.13+
NVIDIA NIM API (nemotron-3.5-super-vl-120b-a12b)
Ollama (qwen3-embedding:0.6b)
PyPDF, Mammoth, Tesseract OCR
Pytest + Pytest-Asyncio
Docker + Docker Compose
```