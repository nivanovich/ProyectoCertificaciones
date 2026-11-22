from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

from app.agents.base import AgentResult, BaseAgent
from app.rag.service import RAGService

logger = logging.getLogger(__name__)

# Campos de metadata disponibles para filtrar en Chroma
_FILTER_FIELDS = {
    "entidad_certificadora": "nombre de la empresa/entidad que emite la certificación (ej: AWS, Microsoft Azure, Google Cloud Platform, Oracle)",
    "estado": "estado de la certificación (valores: Vigente, Vencida)",
    "nombre_certificacion": "nombre exacto de la certificación",
    "nombre_participante": "nombre completo del empleado/participante",
    "un": "unidad de negocio (ej: Digital Technology, IS, AS)",
    "ug": "unidad de gestión o área (ej: Digital Architecture, Engineering)",
    "activo": "si el empleado está activo en la empresa (valores: Activo, Inactivo)",
    "categoria": "categoría del cargo del empleado",
    "hyperscalers_u_otro": "tipo de tecnología (valores: Hyperscalers, Otros)",
}

_INTENT_PROMPT = """Eres un asistente que analiza preguntas sobre certificaciones de empleados.

Campos de metadata disponibles para filtrar:
{fields}

Pregunta del usuario: "{question}"

Responde SOLO con un JSON con esta estructura:
{{
  "tipo": "filtro" | "agregacion" | "semantico",
  "filtros": {{}},
  "agrupar_por": ""
}}

Reglas:
- Usa "filtro" cuando la pregunta pide LISTAR todos los registros con una característica (entidad, estado, empleado, etc.).
- Usa "agregacion" cuando la pregunta pide CONTAR, RANKEAR o ENCONTRAR el MÁXIMO/MÍNIMO de algún campo (ej: "quién tiene más", "cuántas tiene cada uno", "top empleados", "ranking de certificaciones").
  - En ese caso indica en "agrupar_por" el campo a agrupar (ej: "nombre_participante").
  - Si hay filtros adicionales (ej: solo AWS), inclúyelos en "filtros".
- Usa "semantico" para preguntas analíticas, comparativas o de contexto que no encajan en filtro o agregación.
- Extrae los valores exactamente como aparecen en los datos (respeta mayúsculas).
- Si se menciona "vigente" o "vencida", inclúyelo en "filtros.estado" con primera letra mayúscula.
- Si la pregunta pide "cualquiera" o "independiente del estado", NO incluyas el filtro de estado.

Ejemplos:
- "dame todos con AWS" → {{"tipo": "filtro", "filtros": {{"entidad_certificadora": "AWS"}}, "agrupar_por": ""}}
- "empleados con cert AWS vigente" → {{"tipo": "filtro", "filtros": {{"entidad_certificadora": "AWS", "estado": "Vigente"}}, "agrupar_por": ""}}
- "quién tiene más certificaciones" → {{"tipo": "agregacion", "filtros": {{}}, "agrupar_por": "nombre_participante"}}
- "quién tiene más certs AWS" → {{"tipo": "agregacion", "filtros": {{"entidad_certificadora": "AWS"}}, "agrupar_por": "nombre_participante"}}
- "top 5 empleados por certificaciones" → {{"tipo": "agregacion", "filtros": {{}}, "agrupar_por": "nombre_participante"}}
- "cuántas certs vigentes tiene cada entidad" → {{"tipo": "agregacion", "filtros": {{"estado": "Vigente"}}, "agrupar_por": "entidad_certificadora"}}

JSON de respuesta:"""


class ResearchAgent(BaseAgent):
    name = "research"

    def __init__(self, rag: RAGService):
        self.rag = rag

    def _detect_intent(self, question: str, llm) -> dict:
        """Usa el LLM para detectar si la pregunta requiere filtro, agregación o búsqueda semántica."""
        fields_desc = "\n".join(f"- {k}: {v}" for k, v in _FILTER_FIELDS.items())
        prompt = _INTENT_PROMPT.format(fields=fields_desc, question=question)
        try:
            response = llm.invoke(prompt)
            text = getattr(response, "content", str(response)).strip()
            # Limpiar posible markdown
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            data = json.loads(text)
            tipo = data.get("tipo", "semantico")
            filtros = data.get("filtros", {})
            agrupar_por = data.get("agrupar_por", "")
            logger.info(f"Intención detectada: tipo={tipo}, filtros={filtros}, agrupar_por={agrupar_por}")
            return {"tipo": tipo, "filtros": filtros, "agrupar_por": agrupar_por}
        except Exception as e:
            logger.warning(f"Error detectando intención, usando semántico: {e}")
            return {"tipo": "semantico", "filtros": {}, "agrupar_por": ""}

    def run(self, task: str, state: Dict[str, Any]) -> AgentResult:
        question = state.get("question") or task
        llm = getattr(self.rag, "llm", None)

        intent = {"tipo": "semantico", "filtros": {}, "agrupar_por": ""}
        if llm:
            intent = self._detect_intent(question, llm)

        tipo = intent["tipo"]
        filtros = intent["filtros"]
        agrupar_por = intent["agrupar_por"]

        if tipo in ("filtro", "agregacion"):
            # Construir where clause para Chroma
            where = None
            if filtros:
                if len(filtros) == 1:
                    where = filtros
                else:
                    where = {"$and": [{k: v} for k, v in filtros.items()]}
            sources = self.rag.retrieve_by_filter(where) if where else self.rag.retrieve_by_filter({"type": "xlsx"})
            logger.info(f"{tipo.upper()} aplicado (filtros={filtros}) → {len(sources)} resultados")

            if tipo == "agregacion" and agrupar_por:
                # Hacer el conteo en Python
                from collections import Counter
                counter: Counter = Counter()
                for s in sources:
                    key = s.metadata.get(agrupar_por, "?")
                    counter[key] += 1
                state["aggregation"] = {"campo": agrupar_por, "conteo": counter.most_common(20)}
                logger.info(f"Top 5 por {agrupar_por}: {counter.most_common(5)}")
        else:
            sources = self.rag.retrieve(question, k=int(state.get("k", 4)))
            logger.info(f"Búsqueda semántica → {len(sources)} resultados")

        state["sources"] = sources
        state["search_type"] = tipo
        state["applied_filters"] = filtros
        state["agrupar_por"] = agrupar_por
        return AgentResult(
            message=f"[{tipo.upper()}] Recuperados {len(sources)} fragmentos.",
            data={"sources": [s.__dict__ for s in sources]},
        )
