import logging
from typing import List
import httpx
import asyncio
from app.config import settings

logger = logging.getLogger(__name__)


class OllamaClient:
    """Cliente para API Ollama local (embeddings)."""

    def __init__(self):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.embedding_model = settings.ollama_embedding_model
        self.timeout = settings.ollama_timeout

    async def create_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Gera embeddings via Ollama API /api/embeddings.
        Ollama aceita um texto por vez, então fazemos batch sequencial.
        """
        if not texts:
            return []

        embeddings = []
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for i, text in enumerate(texts):
                try:
                    payload = {
                        "model": self.embedding_model,
                        "prompt": text,
                    }
                    
                    response = await client.post(
                        f"{self.base_url}/api/embeddings",
                        json=payload,
                    )
                    
                    if response.status_code != 200:
                        logger.error(f"Ollama embeddings error {response.status_code}: {response.text}")
                        raise Exception(f"Ollama API error: {response.status_code} {response.text}")
                    
                    data = response.json()
                    embedding = data.get("embedding", [])
                    
                    if not embedding:
                        logger.warning(f"Empty embedding for text {i}")
                        embedding = [0.0] * 1024  # fallback dimension
                    
                    embeddings.append(embedding)
                    
                except httpx.TimeoutException as e:
                    logger.error(f"Ollama timeout for text {i}: {e}")
                    raise
                except httpx.RequestError as e:
                    logger.error(f"Ollama request error for text {i}: {e}")
                    raise
                except Exception as e:
                    logger.error(f"Ollama unexpected error for text {i}: {e}")
                    raise

        logger.info(f"Ollama embeddings: {len(embeddings)} embeddings generated with model {self.embedding_model}")
        return embeddings

    async def health_check(self) -> bool:
        """Verifica se Ollama está rodando e modelo existe."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Verifica se o modelo existe
                response = await client.get(f"{self.base_url}/api/tags")
                if response.status_code != 200:
                    return False
                
                data = response.json()
                models = [m.get("name", "") for m in data.get("models", [])]
                return self.embedding_model in models
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False


# Singleton instance
ollama_client = OllamaClient()