import uuid
from uuid import uuid4
from typing import Optional, Dict, Any, List
import httpx
from app.config import settings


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

    async def send_message(self, session_id: str, content: str, agent_id: str = None) -> Dict[str, Any]:
        """Envia mensagem para o OpenClaw via HTTP /v1/chat/completions."""
        # Não precisamos do session_id para o OpenClaw HTTP API
        # Usamos o agent_id do usuário para determinar o modelo
        # O conteúdo é enviado diretamente

        # Para manter histórico, usamos apenas o conteúdo atual
        # (o histórico é gerenciado pelo nosso banco)
        model = f"openclaw/{agent_id or settings.openclaw_default_agent_id or 'lora-assistent'}"

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.api_base}/v1/chat/completions",
                headers=self._headers(),
                json={
                    "model": model,
                    "messages": [
                        {"role": "user", "content": content},
                    ],
                    "stream": False,
                },
            )

        if response.status_code != 200:
            raise Exception(f"OpenClaw API error: {response.status_code} {response.text}")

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