from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base import AgentResult
from app.agents.research import ResearchAgent
from app.agents.writer import WriterAgent
from app.rag.service import RAGService


class Supervisor:
    """
    Supervisor mínimo:
    - Siempre hace research (retrieve)
    - Luego writer (answer con citas)
    """

    def __init__(self, rag: RAGService):
        self.rag = rag
        self.research = ResearchAgent(rag)
        self.writer = WriterAgent(rag)

    def run(self, task: str, state: Dict[str, Any] | None = None) -> AgentResult:
        state = state or {}
        state.setdefault("question", task)
        self.research.run(task, state)
        return self.writer.run(task, state)
