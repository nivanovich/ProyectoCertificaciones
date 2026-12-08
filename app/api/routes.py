from __future__ import annotations

import os
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.agents.supervisor import Supervisor
from app.logging_config import setup_logging
from app.rag.service import RAGService

setup_logging()

router = APIRouter()

# Instancias globales (compartidas)
_rag_service: Optional[RAGService] = None
_supervisor: Optional[Supervisor] = None


def get_rag_service() -> RAGService:
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service


def get_supervisor() -> Supervisor:
    global _supervisor
    if _supervisor is None:
        rag = get_rag_service()
        _supervisor = Supervisor(rag)
    return _supervisor


class AskRequest(BaseModel):
    question: str
    k: Optional[int] = 4
    collection: Optional[str] = None


class AskResponse(BaseModel):
    answer: str
    sources: list


@router.post("/ask", response_model=AskResponse)
async def ask_endpoint(req: AskRequest):
    """
    Endpoint para consultas RAG.
    """
    try:
        if req.collection:
            os.environ["CHROMA_COLLECTION"] = req.collection

        rag = get_rag_service()
        sup = get_supervisor()
        state = {"question": req.question, "k": req.k}
        result = sup.run(req.question, state=state)

        sources = state.get("sources", [])
        return AskResponse(
            answer=result.message,
            sources=[s.__dict__ for s in sources]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class AgentTaskRequest(BaseModel):
    task: str
    k: Optional[int] = 4
    collection: Optional[str] = None


class AgentTaskResponse(BaseModel):
    result: str


@router.post("/agent", response_model=AgentTaskResponse)
async def agent_endpoint(req: AgentTaskRequest):
    """
    Endpoint para tareas multiagente.
    """
    try:
        if req.collection:
            os.environ["CHROMA_COLLECTION"] = req.collection

        sup = get_supervisor()
        result = sup.run(req.task, state={"k": req.k})

        return AgentTaskResponse(result=result.message)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health():
    """Health check."""
    return {"status": "ok"}
