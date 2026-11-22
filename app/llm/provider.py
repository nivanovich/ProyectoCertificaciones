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

    raise ValueError(f"PROVIDER no soportado: {settings.provider!r}")
