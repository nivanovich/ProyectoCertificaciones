from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Providers
    provider: str = "openai"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    # Chroma
    chroma_persist_dir: str = "storage/chroma"
    chroma_collection: str = "default"

    # Chunking
    chunk_size: int = 500
    chunk_overlap: int = 50

    # Runtime
    log_level: str = "INFO"


settings = Settings()
