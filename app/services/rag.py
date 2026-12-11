import re
import math
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import numpy as np
from uuid import uuid4
from app.services.nvidia_nim import nvidia_nim_client
from app.services.ollama import ollama_client
from app.models import DocumentChunk
from app.config import settings

logger = logging.getLogger(__name__)


class RAGService:
    """Serviço RAG para chunking semântico, embeddings e retrieval por sessão."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.chunk_size = settings.rag_chunk_size
        self.chunk_overlap = settings.rag_chunk_overlap
        self.top_k = settings.rag_top_k
        self.embedding_provider = settings.rag_embedding_provider  # "ollama" ou "nim"

    # ---- CHUNKING SEMÂNTICO ----
    def semantic_chunk(self, text: str, document_name: str) -> List[Dict[str, Any]]:
        """
        Divide texto em chunks semânticos preservando estrutura.
        Estratégia:
        1. Split por headers markdown (# ## ###)
        2. Split por parágrafos (\n\n)
        3. Merge chunks pequenos até ~chunk_size tokens
        4. Adiciona overlap entre chunks adjacentes
        """
        if not text or not text.strip():
            return []

        # Normaliza quebras de linha
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # 1. Primeiro tenta split por headers markdown
        sections = self._split_by_markdown_headers(text)

        # 2. Para cada section, split por parágrafos
        all_chunks = []
        for section in sections:
            section_chunks = self._split_into_paragraphs(section["content"], section.get("header", ""))
            all_chunks.extend(section_chunks)

        # 3. Merge chunks pequenos e adiciona overlap
        merged_chunks = self._merge_and_overlap_chunks(all_chunks)

        # 4. Adiciona metadata
        for i, chunk in enumerate(merged_chunks):
            chunk["chunk_index"] = i
            chunk["document_name"] = document_name
            chunk["token_count"] = self._estimate_tokens(chunk["content"])

        logger.info(f"Semantic chunking: {len(merged_chunks)} chunks from '{document_name}' ({len(text)} chars)")
        return merged_chunks

    def _split_by_markdown_headers(self, text: str) -> List[Dict[str, Any]]:
        """Split texto por headers markdown (# ## ### etc)."""
        # Regex para encontrar headers markdown
        header_pattern = r"^(#{1,6})\s+(.+)$"
        lines = text.split("\n")

        sections = []
        current_section = {"header": "", "content": "", "level": 0}
        in_code_block = False

        for line in lines:
            # Detecta blocos de código
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                current_section["content"] += line + "\n"
                continue

            if not in_code_block:
                match = re.match(header_pattern, line)
                if match:
                    # Salva section anterior se tem conteúdo
                    if current_section["content"].strip():
                        sections.append(current_section)

                    # Nova section
                    level = len(match.group(1))
                    header = match.group(2).strip()
                    current_section = {
                        "header": header,
                        "content": line + "\n",
                        "level": level,
                    }
                    continue

            current_section["content"] += line + "\n"

        # Adiciona última section
        if current_section["content"].strip():
            sections.append(current_section)

        # Se não encontrou headers, trata tudo como uma section
        if len(sections) <= 1 and not any(s["header"] for s in sections):
            return [{"header": "", "content": text, "level": 0}]

        return sections

    def _split_into_paragraphs(self, text: str, header: str = "") -> List[Dict[str, Any]]:
        """Split texto em parágrafos mantendo header."""
        # Split por quebras duplas (parágrafos)
        paragraphs = re.split(r"\n\s*\n", text)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        chunks = []
        for para in paragraphs:
            if not para:
                continue
            content = f"{header}\n\n{para}" if header else para
            chunks.append({
                "content": content,
                "header": header,
            })

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Estima tokens (aprox: 1 token = 4 chars em português)."""
        return max(1, len(text) // 4)

    def _merge_and_overlap_chunks(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Merge chunks pequenos e adiciona overlap."""
        if not chunks:
            return []

        merged = []
        current_chunk = {"content": "", "header": ""}

        for chunk in chunks:
            content = chunk["content"]
            header = chunk.get("header", "")
            estimated_tokens = self._estimate_tokens(content)

            # Se chunk atual + novo chunk excede tamanho, finaliza atual
            current_tokens = self._estimate_tokens(current_chunk["content"])
            if current_tokens + estimated_tokens > self.chunk_size and current_chunk["content"]:
                merged.append(current_chunk)
                # Inicia novo chunk com overlap do final do anterior
                overlap_text = self._get_overlap_text(current_chunk["content"])
                current_chunk = {
                    "content": overlap_text + "\n\n" + content if overlap_text else content,
                    "header": header,
                }
            else:
                # Adiciona ao chunk atual
                if current_chunk["content"]:
                    current_chunk["content"] += "\n\n" + content
                else:
                    current_chunk["content"] = content
                if header and not current_chunk.get("header"):
                    current_chunk["header"] = header

        # Adiciona último chunk
        if current_chunk["content"]:
            merged.append(current_chunk)

        # Pós-processamento: split chunks que ainda são muito grandes
        final_chunks = []
        for chunk in merged:
            if self._estimate_tokens(chunk["content"]) <= self.chunk_size * 1.5:
                final_chunks.append(chunk)
            else:
                # Split forçado por sentenças
                final_chunks.extend(self._force_split_chunk(chunk))

        return final_chunks

    def _get_overlap_text(self, text: str) -> str:
        """Extrai últimas ~overlap tokens do texto."""
        words = text.split()
        overlap_words = min(self.chunk_overlap * 4 // 5, len(words))  # aprox tokens->words
        if overlap_words <= 0:
            return ""
        return " ".join(words[-overlap_words:])

    def _force_split_chunk(self, chunk: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Split forçado de chunks muito grandes por sentenças."""
        content = chunk["content"]
        header = chunk.get("header", "")

        # Split por sentenças (pontuação + espaço)
        sentences = re.split(r"(?<=[.!?])\s+", content)
        sentences = [s.strip() for s in sentences if s.strip()]

        sub_chunks = []
        current = ""

        for sentence in sentences:
            test_content = (current + " " + sentence).strip() if current else sentence
            if self._estimate_tokens(test_content) > self.chunk_size and current:
                sub_chunks.append({
                    "content": (header + "\n\n" + current).strip() if header else current,
                    "header": header,
                })
                current = sentence
            else:
                current = test_content

        if current:
            sub_chunks.append({
                "content": (header + "\n\n" + current).strip() if header else current,
                "header": header,
            })

        return sub_chunks

    # ---- EMBEDDINGS ----
    async def embed_chunks(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Gera embeddings para lista de chunks via provider configurado (Ollama ou NIM)."""
        if not chunks:
            return []

        texts = [chunk["content"] for chunk in chunks]
        
        try:
            if self.embedding_provider == "ollama":
                embeddings = await ollama_client.create_embeddings(texts)
                logger.info(f"Embeddings generated via Ollama ({settings.ollama_embedding_model})")
            else:
                embeddings = await nvidia_nim_client.create_embeddings(texts)
                logger.info(f"Embeddings generated via NIM ({settings.nvidia_nim_embedding_model})")
            
            for chunk, emb in zip(chunks, embeddings):
                chunk["embedding"] = emb
            return chunks
        except Exception as e:
            logger.error(f"Failed to embed chunks via {self.embedding_provider}: {e}")
            raise

    # ---- PERSISTÊNCIA ----
    async def save_chunks(
        self,
        session_id: str,
        user_id: int,
        document_name: str,
        chunks: List[Dict[str, Any]],
    ) -> int:
        """Salva chunks + embeddings no MySQL (JSON)."""
        if not chunks:
            return 0

        saved_count = 0
        for chunk in chunks:
            if "embedding" not in chunk:
                logger.warning(f"Chunk missing embedding, skipping: {chunk.get('chunk_index', '?')}")
                continue

            doc_chunk = DocumentChunk(
                id=str(uuid4()),
                session_id=session_id,
                user_id=user_id,
                document_name=document_name,
                chunk_index=chunk["chunk_index"],
                content=chunk["content"],
                embedding=chunk["embedding"],  # JSON array
                token_count=chunk.get("token_count", 0),
            )
            self.db.add(doc_chunk)
            saved_count += 1

        await self.db.flush()
        logger.info(f"Saved {saved_count} chunks for session {session_id}, doc '{document_name}'")
        return saved_count

    # ---- RETRIEVAL (COSINE SIMILARITY) ----
    def cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calcula similaridade de cosseno entre dois vetores."""
        try:
            a_np = np.array(a, dtype=np.float32)
            b_np = np.array(b, dtype=np.float32)
            norm_a = np.linalg.norm(a_np)
            norm_b = np.linalg.norm(b_np)
            if norm_a == 0 or norm_b == 0:
                return 0.0
            return float(np.dot(a_np, b_np) / (norm_a * norm_b))
        except Exception as e:
            logger.error(f"Cosine similarity error: {e}")
            return 0.0

    async def retrieve_context(
        self,
        session_id: str,
        query: str,
        top_k: Optional[int] = None,
        user_id: Optional[int] = None,
        fallback_to_user_sessions: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Busca top-K chunks mais relevantes para a query na sessão.
        1. Gera embedding da query (via provider configurado)
        2. Busca TODOS chunks da sessão (MySQL)
        3. Calcula cosine similarity em Python
        4. Retorna top-K ordenados por score
        
        Se não encontrar chunks na sessão e fallback_to_user_sessions=True,
        busca nas outras sessões do mesmo usuário (apenas mesmo user_id).
        """
        top_k = top_k or self.top_k

        if not settings.rag_enabled:
            return []

        try:
            # 1. Embedding da query via provider configurado
            if self.embedding_provider == "ollama":
                query_embeddings = await ollama_client.create_embeddings([query])
            else:
                query_embeddings = await nvidia_nim_client.create_embeddings([query])
            
            if not query_embeddings:
                return []
            query_emb = query_embeddings[0]

            # 2. Busca chunks da sessão
            result = await self.db.execute(
                select(DocumentChunk).where(DocumentChunk.session_id == session_id)
            )
            chunks = result.scalars().all()

            # Se não encontrou chunks na sessão e tem user_id, busca nas outras sessões do usuário
            if not chunks and fallback_to_user_sessions and user_id:
                logger.info(f"RAG: No chunks in session {session_id}, falling back to user {user_id} other sessions")
                result = await self.db.execute(
                    select(DocumentChunk)
                    .where(
                        DocumentChunk.user_id == user_id,
                        DocumentChunk.session_id != session_id
                    )
                )
                chunks = result.scalars().all()
                if chunks:
                    logger.info(f"RAG fallback: Found {len(chunks)} chunks in other sessions of user {user_id}")

            if not chunks:
                return []

            # 3. Score similarity
            scored = []
            for chunk in chunks:
                try:
                    score = self.cosine_similarity(query_emb, chunk.embedding)
                    scored.append({
                        "chunk": chunk,
                        "score": score,
                        "content": chunk.content,
                        "document_name": chunk.document_name,
                        "chunk_index": chunk.chunk_index,
                    })
                except Exception as e:
                    logger.warning(f"Error scoring chunk {chunk.id}: {e}")
                    continue

            # 4. Top-K
            scored.sort(key=lambda x: x["score"], reverse=True)
            top_chunks = scored[:top_k]

            logger.info(f"RAG retrieve: session={session_id}, query_len={len(query)}, "
                       f"total_chunks={len(chunks)}, returned={len(top_chunks)}")
            return top_chunks

        except Exception as e:
            logger.error(f"RAG retrieve_context error: {e}")
            return []

    # ---- PIPELINE COMPLETO UPLOAD ----
    async def process_upload(
        self,
        session_id: str,
        user_id: int,
        file_name: str,
        extracted_text: str,
    ) -> int:
        """Pipeline: chunk -> embed -> save"""
        if not extracted_text or not extracted_text.strip():
            return 0

        # 1. Chunking semântico
        chunks = self.semantic_chunk(extracted_text, file_name)

        if not chunks:
            logger.warning(f"No chunks generated for {file_name}")
            return 0

        # 2. Embeddings
        chunks = await self.embed_chunks(chunks)

        # 3. Save
        return await self.save_chunks(session_id, user_id, file_name, chunks)

    # ---- FORMATAR CONTEXTO PARA PROMPT ----
    def format_context_for_prompt(self, retrieved_chunks: List[Dict[str, Any]]) -> str:
        """Formata chunks recuperados para injeção no system prompt."""
        if not retrieved_chunks:
            return ""

        context_parts = ["\n[CONTEXTO RECUPERADO DA SESSÃO]\n"]
        for i, item in enumerate(retrieved_chunks, 1):
            chunk = item.get("chunk", item)
            score = item.get("score", 0)
            doc_name = chunk.document_name if hasattr(chunk, "document_name") else chunk.get("document_name", "?")
            chunk_idx = chunk.chunk_index if hasattr(chunk, "chunk_index") else chunk.get("chunk_index", "?")
            content = chunk.content if hasattr(chunk, "content") else chunk.get("content", "")

            context_parts.append(
                f"\n--- Documento: {doc_name} (trecho {chunk_idx}, relevância: {score:.3f}) ---\n"
                f"{content}\n"
            )
        context_parts.append("[FIM DO CONTEXTO]\n")

        return "".join(context_parts)


# Import uuid aqui para evitar circular import
from uuid import uuid4