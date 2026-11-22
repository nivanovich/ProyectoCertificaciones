from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base import AgentResult, BaseAgent
from app.rag.data_types import SourceChunk
from app.rag.service import RAGService


class WriterAgent(BaseAgent):
    name = "writer"

    def __init__(self, rag: RAGService):
        self.rag = rag

    # Cuando hay más de este número de fuentes, generamos la respuesta directamente
    # desde metadata sin enviar todo el texto al LLM (evita truncamiento de contexto)
    _DIRECT_LISTING_THRESHOLD = 20

    def run(self, task: str, state: Dict[str, Any]) -> AgentResult:
        from app.rag.data_types import AnswerWithSources
        question = state.get("question") or task
        k = int(state.get("k", 4))
        search_type = state.get("search_type", "semantico")

        # Si ResearchAgent ya recuperó fuentes, usarlas directamente
        pre_sources: List[SourceChunk] = state.get("sources") or []

        # --- Tipo AGREGACION: responder desde el conteo Python ---
        aggregation = state.get("aggregation")
        if search_type == "agregacion" and aggregation:
            campo = aggregation["campo"]
            conteo = aggregation["conteo"]  # lista de (valor, count) ordenada por count desc
            applied_filters = state.get("applied_filters", {})
            filter_desc = (", ".join(f"{k}={v}" for k, v in applied_filters.items())) if applied_filters else "todos"

            rows = [f"{i+1}. {val}: {count} certificacion(es)" for i, (val, count) in enumerate(conteo)]
            answer_text = (
                f"Top {len(conteo)} por '{campo}' (filtro: {filter_desc}):\n\n"
                + "\n".join(rows)
            )
            result = AnswerWithSources(answer=answer_text, sources=pre_sources[:5])

        elif pre_sources and (search_type == "filtro" or len(pre_sources) > self._DIRECT_LISTING_THRESHOLD):
            # Con filtro o muchos resultados: listar directamente desde metadata sin pasar por LLM
            applied_filters = state.get("applied_filters", {})
            filter_desc = ", ".join(f"{k}={v}" for k, v in applied_filters.items()) if applied_filters else "filtro aplicado"

            rows = []
            for i, s in enumerate(pre_sources, 1):
                m = s.metadata
                nombre = m.get("nombre_participante", "?")
                cert = m.get("nombre_certificacion", "?")
                estado = m.get("estado", "?")
                fecha_exp = m.get("fecha_expiracion", "?")
                entidad = m.get("entidad_certificadora", "?")
                rows.append(f"{i}. {nombre} | {entidad} | {cert} | {estado} | Expira: {fecha_exp}")

            answer_text = (
                f"Se encontraron {len(pre_sources)} registros con el criterio: {filter_desc}\n\n"
                + "\n".join(rows)
            )
            result = AnswerWithSources(answer=answer_text, sources=pre_sources)

        elif pre_sources:
            # Pocos resultados: usar LLM para responder con citas
            context = "\n\n".join(
                [
                    f"[{i+1}] {s.content}\nMETA: {s.metadata}"
                    for i, s in enumerate(pre_sources)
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
            answer_obj = self.rag.llm.invoke(prompt)
            answer_text = getattr(answer_obj, "content", str(answer_obj))
            result = AnswerWithSources(answer=answer_text, sources=pre_sources)
        else:
            result = self.rag.answer_with_citations(question, k=k)

        state["final_answer"] = result.answer
        return AgentResult(message=result.answer, data={"sources": [s.__dict__ for s in result.sources]})
