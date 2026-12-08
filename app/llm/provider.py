from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.settings import settings

try:
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings
except Exception:  # pragma: no cover
    ChatOpenAI = None  # type: ignore
    OpenAIEmbeddings = None  # type: ignore


@dataclass(frozen=True)
class LLMAndEmbeddings:
    llm: Any
    embeddings: Any


def get_llm_and_embeddings() -> LLMAndEmbeddings:
    provider = settings.provider.lower().strip()

    if provider == "openai":
        if ChatOpenAI is None or OpenAIEmbeddings is None:
            raise RuntimeError(
                "Dependencias de OpenAI no disponibles. Instala 'langchain-openai'."
            )

        if not settings.openai_api_key:
            raise RuntimeError(
                "OPENAI_API_KEY no está configurado. Define la variable en .env"
            )

        llm = ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,  # type: ignore[arg-type]
            temperature=0,
        )
        embeddings = OpenAIEmbeddings(
            model=settings.openai_embedding_model,
            api_key=settings.openai_api_key,  # type: ignore[arg-type]
        )
        return LLMAndEmbeddings(llm=llm, embeddings=embeddings)

    elif provider == "bedrock":
        try:
            from langchain_aws import BedrockLLM
            from langchain_aws.embeddings import BedrockEmbeddings
        except ImportError:
            raise RuntimeError(
                "Dependencias de Bedrock no disponibles. Instala 'langchain-aws'."
            )

        # Configurar credenciales Bedrock
        bedrock_kwargs = {
            "region_name": settings.bedrock_region,
        }
        if settings.bedrock_access_key and settings.bedrock_secret_key:
            bedrock_kwargs.update({
                "aws_access_key_id": settings.bedrock_access_key,
                "aws_secret_access_key": settings.bedrock_secret_key,
            })
        # Si no proporcionas credenciales, se usan las del perfil IAM local

        llm = BedrockLLM(
            model_id=settings.bedrock_model_id,
            model_kwargs={"temperature": 0},
            region_name=settings.bedrock_region,
        )

        embeddings = BedrockEmbeddings(
            model_id=settings.bedrock_embeddings_model,
            region_name=settings.bedrock_region,
        )

        return LLMAndEmbeddings(llm=llm, embeddings=embeddings)

    raise ValueError(f"PROVIDER no soportado: {settings.provider!r}")
