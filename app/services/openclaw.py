import uuid
from uuid import uuid4
from typing import Optional, Dict, Any, List
import httpx
import asyncio
import logging
from app.config import settings

logger = logging.getLogger(__name__)


class OpenClawClient:
    def __init__(self):
        self.api_base = settings.openclaw_ws_url.replace("ws://", "http://").replace("wss://", "https://")
        self.token = settings.openclaw_token

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
        }

    async def create_session(self, agent_id: str, owner_id: str) -> Dict[str, Any]:
        """Cria sessão apenas no lado do cliente (banco local).
        O OpenClaw não expõe session.create via HTTP REST."""
        return {
            "id": str(uuid4()),
            "agentId": agent_id,
            "ownerId": owner_id,
            "mode": "run",
        }

    async def _send_with_retry(
        self,
        payload: Dict[str, Any],
        timeout: float,
        max_retries: int,
        backoff: float,
    ) -> httpx.Response:
        """Envia request com retry exponencial para timeouts e erros 5xx."""
        last_exception = None

        for attempt in range(max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(
                        f"{self.api_base}/v1/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    )

                # Sucesso (2xx) - retorna response
                if 200 <= response.status_code < 300:
                    return response

                # Erro 4xx - não tenta novamente (exceto 429 rate limit)
                if 400 <= response.status_code < 500 and response.status_code != 429:
                    response.raise_for_status()

                # Erro 5xx ou 429 - tenta novamente
                logger.warning(
                    f"OpenClaw returned {response.status_code}, attempt {attempt + 1}/{max_retries + 1}"
                )

            except httpx.ReadTimeout as e:
                last_exception = e
                logger.warning(f"OpenClaw read timeout (attempt {attempt + 1}/{max_retries + 1}): {e}")
            except httpx.ConnectTimeout as e:
                last_exception = e
                logger.warning(f"OpenClaw connect timeout (attempt {attempt + 1}/{max_retries + 1}): {e}")
            except httpx.RequestError as e:
                last_exception = e
                logger.warning(f"OpenClaw request error (attempt {attempt + 1}/{max_retries + 1}): {e}")

            # Se não é a última tentativa, espera antes de retry
            if attempt < max_retries:
                wait_time = backoff ** attempt
                logger.info(f"Retrying in {wait_time}s...")
                await asyncio.sleep(wait_time)

        # Todas as tentativas falharam
        if last_exception:
            raise last_exception
        raise Exception(f"OpenClaw API failed after {max_retries + 1} attempts")

    async def send_message(
        self,
        session_id: str,
        content: str,
        agent_id: str = None,
        is_upload: bool = False,
        message_history: List[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Envia mensagem para o OpenClaw via HTTP /v1/chat/completions.

        Args:
            session_id: ID da sessão (usado para logging)
            content: Conteúdo da mensagem atual
            agent_id: ID do agente (usa default se não informado)
            is_upload: Se True, usa timeout maior para uploads de arquivo
            message_history: Histórico de mensagens [{role, content}, ...] para manter contexto
        """
        model = f"openclaw/{agent_id or settings.openclaw_default_agent_id or 'lora-assistent'}"

        # Usa timeout maior para uploads de arquivo
        timeout = settings.openclaw_upload_timeout if is_upload else settings.openclaw_timeout
        max_retries = settings.openclaw_max_retries
        backoff = settings.openclaw_retry_backoff

        # Constrói array de mensagens com histórico + mensagem atual
        messages = []
        if message_history:
            messages.extend(message_history)
        messages.append({"role": "user", "content": content})

        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
        }

        logger.info(f"Sending message to OpenClaw (model={model}, timeout={timeout}s, upload={is_upload}, history={len(messages)} msgs)")

        response = await self._send_with_retry(payload, timeout, max_retries, backoff)

        data = response.json()
        content_text = data.get("choices", [{}])[0].get("message", {}).get("content", "")

        return {
            "message": {
                "content": content_text,
                "role": "assistant",
            }
        }

    async def get_messages(self, session_id: str) -> List[Dict[str, Any]]:
        """Não implementado via OpenClaw HTTP - histórico fica no nosso banco."""
        return []

    async def list_sessions(self, agent_id: str, owner_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Não implementado via OpenClaw HTTP - sessões ficam no nosso banco."""
        return []

    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return None

    async def delete_session(self, session_id: str) -> None:
        pass

    async def close(self):
        pass


# Singleton instance
openclaw_client = OpenClawClient()