from __future__ import annotations

from langchain_community.vectorstores import Chroma

from app.settings import settings


def get_vectorstore(embeddings) -> Chroma:
    return Chroma(
        collection_name=settings.chroma_collection,
        persist_directory=settings.chroma_persist_dir,
        embedding_function=embeddings,
    )
