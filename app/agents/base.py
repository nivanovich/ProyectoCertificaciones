from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class AgentResult:
    message: str
    data: Dict[str, Any] | None = None


class BaseAgent:
    name: str = "base"

    def run(self, task: str, state: Dict[str, Any]) -> AgentResult:  # pragma: no cover
        raise NotImplementedError
