from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class SourceChunk:
    content: str
    metadata: Dict[str, Any]
    score: Optional[float] = None


@dataclass(frozen=True)
class AnswerWithSources:
    answer: str
    sources: List[SourceChunk]
