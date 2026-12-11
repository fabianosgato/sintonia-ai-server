from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from typing import List, Union


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url: str = Field(
        default="mysql+asyncmy://develop:CRT45lt29A@localhost:3306/personalchat_db",
        validation_alias="DATABASE_URL",
    )

    # NVIDIA NIM (para chat completions)
    nvidia_nim_api_key: str = Field(
        default="",
        validation_alias="NVIDIA_NIM_API_KEY",
    )
    nvidia_nim_base_url: str = Field(
        default="https://integrate.api.nvidia.com/v1",
        validation_alias="NVIDIA_NIM_BASE_URL",
    )
    nvidia_nim_chat_model: str = Field(
        default="nvidia/nemotron-3.5-super-vl-120b-a12b",
        validation_alias="NVIDIA_NIM_CHAT_MODEL",
    )
    nvidia_nim_timeout: float = Field(default=120.0, validation_alias="NVIDIA_NIM_TIMEOUT")
    nvidia_nim_max_retries: int = Field(default=3, validation_alias="NVIDIA_NIM_MAX_RETRIES")

    # Ollama (para embeddings locais)
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        validation_alias="OLLAMA_BASE_URL",
    )
    ollama_embedding_model: str = Field(
        default="qwen3-embedding:0.6b",
        validation_alias="OLLAMA_EMBEDDING_MODEL",
    )
    ollama_timeout: float = Field(default=60.0, validation_alias="OLLAMA_TIMEOUT")

    # RAG
    rag_enabled: bool = Field(default=True, validation_alias="RAG_ENABLED")
    rag_top_k: int = Field(default=5, validation_alias="RAG_TOP_K")
    rag_chunk_size: int = Field(default=500, validation_alias="RAG_CHUNK_SIZE")
    rag_chunk_overlap: int = Field(default=50, validation_alias="RAG_CHUNK_OVERLAP")
    # Provider de embeddings: "ollama" ou "nim"
    rag_embedding_provider: str = Field(default="ollama", validation_alias="RAG_EMBEDDING_PROVIDER")

    # JWT
    jwt_secret: str = Field(
        default="change-me-in-production",
        validation_alias="JWT_SECRET",
    )
    jwt_algorithm: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    jwt_expire_minutes: int = Field(default=10080, validation_alias="JWT_EXPIRE_MINUTES")

    # Server
    host: str = Field(default="0.0.0.0", validation_alias="HOST")
    port: int = Field(default=3001, validation_alias="PORT")
    environment: str = Field(default="development", validation_alias="ENVIRONMENT")

    # CORS
    cors_origins: Union[List[str], str] = Field(
        default=["https://sintonia-ai.lef-tecnologia.com.br", "http://localhost:5173"],
        validation_alias="CORS_ORIGINS",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Union[List[str], str]) -> List[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    # File Upload
    upload_dir: str = Field(default="/tmp/sintonia-uploads", validation_alias="UPLOAD_DIR")
    max_file_size: int = Field(default=10485760, validation_alias="MAX_FILE_SIZE")


settings = Settings()