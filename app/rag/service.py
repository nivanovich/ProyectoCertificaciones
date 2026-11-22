from __future__ import annotations

import logging
from typing import List, Optional

from langchain_core.documents import Document

from app.llm.provider import get_llm_and_embeddings
from app.rag.data_types import AnswerWithSources, SourceChunk
from app.rag.vectorstore import get_vectorstore

logger = logging.getLogger(__name__)


class RAGService:
    def __init__(self):
        bundle = get_llm_and_embeddings()
        self.llm = bundle.llm
        self.embeddings = bundle.embeddings
        self.vs = get_vectorstore(self.embeddings)

    def add_documents(self, chunks: List[Document]) -> int:
        self.vs.add_documents(chunks)
        return len(chunks)

    def retrieve(self, query: str, k: int = 4, filter: Optional[dict] = None) -> List[SourceChunk]:
        """Recupera documentos por similitud semántica. Si se pasa `filter`, aplica filtro de metadata Chroma."""
        kwargs = {}
        if filter:
            kwargs["filter"] = filter
        docs = self.vs.similarity_search_with_score(query, k=k, **kwargs)
        seen_documents = set()
        out: List[SourceChunk] = []
        for doc, score in docs:
            doc_key = (doc.page_content, frozenset(doc.metadata.items()))
            if doc_key not in seen_documents:
                seen_documents.add(doc_key)
                out.append(SourceChunk(content=doc.page_content, metadata=dict(doc.metadata), score=float(score)))
        return out

    def retrieve_by_filter(self, filter: dict) -> List[SourceChunk]:
        """Recupera TODOS los documentos que cumplan un filtro de metadata, sin límite de k."""
        import chromadb
        from app.settings import settings as _settings
        client = chromadb.PersistentClient(path=_settings.chroma_persist_dir)
        col = client.get_collection(self.vs._collection.name)
        results = col.get(where=filter, include=["documents", "metadatas"])
        out: List[SourceChunk] = []
        docs = results.get("documents") or []
        metas = results.get("metadatas") or []
        for content, meta in zip(docs, metas):
            out.append(SourceChunk(content=content, metadata=dict(meta), score=None))
        return out

    def answer_with_citations(self, question: str, k: int = 4) -> AnswerWithSources:
        sources = self.retrieve(question, k=k)

        context = "\n\n".join(
            [
                f"[{i+1}] {s.content}\nMETA: {s.metadata}"
                for i, s in enumerate(sources)
            ]
        )

        prompt = (
            "Responde la pregunta usando SOLO el contexto entregado. "
            "Si falta información, di explícitamente que no está en las fuentes. "
            "Incluye citas al final de cada frase relevante en formato [n].\n\n"
            f"CONTEXTO:\n{context}\n\n"
            f"PREGUNTA: {question}\n"
            "RESPUESTA:"
        )

        answer = self.llm.invoke(prompt)
        text = getattr(answer, "content", str(answer))
        return AnswerWithSources(answer=text, sources=sources)
