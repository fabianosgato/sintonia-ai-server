import json
import logging
from typing import List, Dict, Any, Optional
import httpx
import asyncio
from app.config import settings

logger = logging.getLogger(__name__)


class NvidiaNimClient:
    """Cliente para API NVIDIA NIM (formato OpenAI-compatible)."""

    def __init__(self):
        self.api_key = settings.nvidia_nim_api_key
        self.base_url = settings.nvidia_nim_base_url.rstrip("/")
        self.chat_model = settings.nvidia_nim_chat_model
        self.timeout = settings.nvidia_nim_timeout
        self.max_retries = settings.nvidia_nim_max_retries

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

    async def _request_with_retry(
        self,
        endpoint: str,
        payload: Dict[str, Any],
        timeout: float = None,
    ) -> httpx.Response:
        """Faz request com retry exponencial para timeouts e erros 5xx."""
        last_exception = None
        timeout = timeout or self.timeout

        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(
                        f"{self.base_url}{endpoint}",
                        headers=self._headers(),
                        json=payload,
                    )

                # Sucesso (2xx)
                if 200 <= response.status_code < 300:
                    return response

                # Erro 4xx - não tenta novamente (exceto 429 rate limit)
                if 400 <= response.status_code < 500 and response.status_code != 429:
                    logger.error(f"NIM API error {response.status_code}: {response.text}")
                    response.raise_for_status()

                # Erro 5xx ou 429 - tenta novamente
                logger.warning(
                    f"NIM returned {response.status_code}, attempt {attempt + 1}/{self.max_retries + 1}"
                )

            except httpx.ReadTimeout as e:
                last_exception = e
                logger.warning(f"NIM read timeout (attempt {attempt + 1}/{self.max_retries + 1}): {e}")
            except httpx.ConnectTimeout as e:
                last_exception = e
                logger.warning(f"NIM connect timeout (attempt {attempt + 1}/{self.max_retries + 1}): {e}")
            except httpx.RequestError as e:
                last_exception = e
                logger.warning(f"NIM request error (attempt {attempt + 1}/{self.max_retries + 1}): {e}")

            # Se não é a última tentativa, espera antes de retry
            if attempt < self.max_retries:
                wait_time = 2 ** attempt
                logger.info(f"Retrying NIM in {wait_time}s...")
                await asyncio.sleep(wait_time)

        # Todas as tentativas falharam
        if last_exception:
            raise last_exception
        raise Exception(f"NIM API failed after {self.max_retries + 1} attempts")

    async def chat_completions(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 8192,
        model: Optional[str] = None,
        message_history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Envia request para /chat/completions (formato OpenAI).
        Retorna resposta completa (não-streaming).
        
        Args:
            messages: Mensagens principais (system + user, etc.)
            message_history: Histórico opcional para prepend (system messages will be preserved)
            temperature: Temperatura para sampling
            max_tokens: Máximo de tokens na resposta (aumentado para 8192 para evitar truncamento)
            model: Modelo a usar (default: settings.nvidia_nim_chat_model)
        """
        model = model or self.chat_model

        # Se tem message_history, combina: system messages do history + messages atuais
        # Evita duplicar system messages
        final_messages = []
        if message_history:
            # Pega apenas system messages do history (primeiros)
            system_msgs = [m for m in message_history if m.get("role") == "system"]
            non_system_history = [m for m in message_history if m.get("role") != "system"]
            final_messages.extend(system_msgs)
            final_messages.extend(non_system_history)
        
        final_messages.extend(messages)

        payload = {
            "model": model,
            "messages": final_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        logger.info(f"NIM chat_completions: model={model}, messages={len(final_messages)}, max_tokens={max_tokens}")

        response = await self._request_with_retry("/chat/completions", payload)

        data = response.json()
        choice = data.get("choices", [{}])[0]
        content = choice.get("message", {}).get("content", "")
        finish_reason = choice.get("finish_reason", "unknown")
        
        # Log finish_reason para debug de truncamento
        if finish_reason != "stop":
            logger.warning(f"NIM finish_reason: {finish_reason} (expected 'stop'). Content length: {len(content)}")
        
        return {
            "content": content,
            "role": "assistant",
            "model": model,
            "usage": data.get("usage", {}),
            "finish_reason": finish_reason,
        }

    async def create_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Gera embeddings para lista de textos via /embeddings.
        Retorna lista de vetores (um por texto).
        """
        if not texts:
            return []

        # NIM embedding API aceita input como string ou array
        # Para múltiplos textos, enviamos como array
        payload = {
            "model": self.embedding_model,
            "input": texts,
            "encoding_format": "float",
        }

        logger.info(f"NIM create_embeddings: model={self.embedding_model}, texts={len(texts)}")

        response = await self._request_with_retry("/embeddings", payload)

        data = response.json()
        embeddings = [item["embedding"] for item in data.get("data", [])]

        # Validação: mesma quantidade de embeddings que textos
        if len(embeddings) != len(texts):
            logger.warning(f"Embedding count mismatch: got {len(embeddings)}, expected {len(texts)}")

        return embeddings

    async def health_check(self) -> bool:
        """Verifica se a API NIM está acessível."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.base_url}/models",
                    headers=self._headers(),
                )
                return response.status_code == 200
        except Exception as e:
            logger.error(f"NIM health check failed: {e}")
            return False


# Singleton instance
nvidia_nim_client = NvidiaNimClient()