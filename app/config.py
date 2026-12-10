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

    # OpenClaw Gateway
    openclaw_ws_url: str = Field(
        default="ws://127.0.0.1:18789",
        validation_alias="OPENCLAW_WS_URL",
    )
    openclaw_token: str = Field(
        default="",
        validation_alias="OPENCLAW_TOKEN",
    )
    openclaw_default_agent_id: str = Field(
        default="lora-assistent",
        validation_alias="OPENCLAW_DEFAULT_AGENT_ID",
    )
    # OpenClaw Timeouts (seconds)
    openclaw_timeout: float = Field(default=60.0, validation_alias="OPENCLAW_TIMEOUT")
    openclaw_upload_timeout: float = Field(default=180.0, validation_alias="OPENCLAW_UPLOAD_TIMEOUT")
    openclaw_max_retries: int = Field(default=2, validation_alias="OPENCLAW_MAX_RETRIES")
    openclaw_retry_backoff: float = Field(default=2.0, validation_alias="OPENCLAW_RETRY_BACKOFF")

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