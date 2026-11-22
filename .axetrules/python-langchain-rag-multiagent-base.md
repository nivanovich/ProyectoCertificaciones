## Brief overview
- Reglas globales para crear un proyecto base en Python orientado a una solución multiagéntica que use RAG con LangChain.
- Priorizar un “scaffold” listo para ejecutar, con una arquitectura modular y componentes intercambiables (LLM, vector store, embeddings, memoria, orquestación de agentes).

## Communication style
- Responder en español por defecto (el usuario lo solicitó en español).
- Ser directo y técnico, evitando relleno conversacional.
- Antes de implementar cambios grandes, presentar una estructura mínima (árbol de carpetas + responsabilidades) y luego proceder iterativamente.

## Development workflow
- Empezar por un esqueleto ejecutable “end-to-end” (ingesta → indexado → retrieval → respuesta), y luego extender a multiagente.
- Mantener los pasos por capas:
  - Configuración y settings (variables de entorno, proveedores).
  - Ingesta y chunking.
  - Indexado y retrieval (RAG).
  - Herramientas (tools) y agentes.
  - Orquestación (router/supervisor) y evaluación.
- Incluir comandos reproducibles (p. ej. `make` o scripts) para: instalar, indexar, correr demo y tests.
- Separar artefactos generados (índices, caches, logs) fuera del código fuente (p. ej. en `./data/` y `./storage/`).

## Architecture guidelines (multi-agent + RAG)
- Modelar RAG como un servicio interno reutilizable por múltiples agentes:
  - `RAGService`: build_index, add_documents, retrieve, answer_with_citations.
- Definir agentes con responsabilidades claras (ejemplos típicos):
  - `ResearchAgent`: hace consultas al RAG.
  - `PlannerAgent`: descompone tareas y decide a qué agente delegar.
  - `WriterAgent`: redacta la respuesta final con citas.
  - `Critic/VerifierAgent` (opcional): valida consistencia y cobertura de fuentes.
- Orquestación recomendada:
  - Un “router/supervisor” que seleccione agentes en base a intención y estado.
  - Estado compartido mínimo (contexto conversacional y “retrieved docs”) para trazabilidad.

## Coding conventions (Python)
- Usar tipado con `typing` y/o `pydantic` para contratos entre módulos (documentos, chunks, resultados de retrieval).
- Preferir clases pequeñas y funciones puras para chunking, normalización y post-procesamiento.
- Estandarizar logging (niveles + trazas por request), evitando `print`.

## RAG implementation preferences
- Diseñar el pipeline para soportar:
  - Diferentes loaders (archivos locales, web, etc.) sin acoplar a un formato.
  - Estrategias de chunking configurables.
  - Distintos vector stores (local vs remoto) con una interfaz común.
- Incluir en el diseño la devolución de citas/sources como salida de primera clase:
  - `answer`: texto
  - `sources`: lista de documentos/fragmentos con metadatos (ruta, página, score, etc.)

## Configuration and secrets
- Centralizar configuración en `.env` + `pydantic-settings` (o equivalente).
- No commitear secretos; incluir `.env.example` con variables requeridas para proveedores de LLM/embeddings.

## Testing and evaluation
- Incluir pruebas mínimas automatizadas:
  - Unit tests para chunking y ranking/post-procesamiento.
  - Smoke test end-to-end para RAG (index → retrieve → answer).
- Preparar un lugar para evaluación (p. ej. `./eval/`) con casos simples y métricas básicas (recall@k, groundedness manual/heurística).

## Documentation expectations
- Incluir un README con:
  - Cómo configurar entorno.
  - Cómo ejecutar indexado y demo.
  - Cómo agregar nuevos agentes/tools.
  - Qué carpetas contienen datos generados.
