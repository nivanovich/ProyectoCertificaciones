import os

import pytest

from app.rag.service import RAGService
from app.rag.ingest import ingest_directory


@pytest.mark.skipif(not os.getenv("OPENAI_API_KEY"), reason="Requiere OPENAI_API_KEY en entorno")
def test_smoke_rag_index_and_answer(tmp_path):
    os.environ["CHROMA_PERSIST_DIR"] = str(tmp_path / "chroma")
    os.environ["CHROMA_COLLECTION"] = "test"

    rag = RAGService()
    chunks, stats = ingest_directory("data/raw")
    assert stats.chunks > 0

    rag.add_documents(chunks)
    result = rag.answer_with_citations("¿Cuántos módulos deben completar los empleados?", k=3)
    assert result.answer
    assert len(result.sources) > 0
