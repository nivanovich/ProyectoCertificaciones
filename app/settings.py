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

    # Bedrock
    bedrock_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"
    bedrock_embeddings_model: str = "amazon.titan-embed-text-v2:0"
    bedrock_access_key: str = ""
    bedrock_secret_key: str = ""

    # Chroma
    chroma_persist_dir: str = "storage/chroma"
    chroma_collection: str = "default"

    # PostgreSQL (opcional, para PgVector)
    postgres_url: str = ""

    # Chunking
    chunk_size: int = 500
    chunk_overlap: int = 50

    # Runtime
    log_level: str = "INFO"


settings = Settings()
