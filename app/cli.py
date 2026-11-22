from __future__ import annotations

import json
import os
from typing import Optional

import typer
from rich import print
from rich.panel import Panel

from app.logging_config import setup_logging
from app.rag.ingest import ingest_directory
from app.rag.service import RAGService
from app.agents.supervisor import Supervisor

app = typer.Typer(add_completion=False)


@app.command()
def index(
    input_dir: str = typer.Option("data/raw", help="Directorio con documentos a indexar"),
    collection: Optional[str] = typer.Option(None, help="Nombre de colección (override)"),
    reset: bool = typer.Option(True, help="Eliminar colección antes de indexar (evita duplicados)"),
):
    """
    Ingesta + indexado en Chroma.
    """
    setup_logging()

    if collection:
        os.environ["CHROMA_COLLECTION"] = collection

    collection_name = os.environ.get("CHROMA_COLLECTION", "default")

    if reset:
        import chromadb
        from app.settings import settings
        client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        try:
            client.delete_collection(collection_name)
            print(f"[yellow]Colección '{collection_name}' eliminada (reset)[/yellow]")
        except Exception:
            pass

    rag = RAGService()
    chunks, stats = ingest_directory(input_dir)
    n = rag.add_documents(chunks)

    print(
        Panel.fit(
            f"[bold]Indexado OK[/bold]\n"
            f"files={stats.files} documents={stats.documents} chunks={stats.chunks}\n"
            f"added={n}\n"
            f"collection={os.environ.get('CHROMA_COLLECTION', 'default')}"
        )
    )


@app.command()
def ask(
    question: str = typer.Option(..., help="Pregunta para el RAG"),
    collection: Optional[str] = typer.Option(None, help="Nombre de colección (override)"),
    k: int = typer.Option(4, help="Top-k retrieval"),
):
    """
    Pregunta al RAG y devuelve respuesta con citas.
    El agente detecta automáticamente si usar búsqueda semántica o filtro por metadata.
    """
    setup_logging()
    if collection:
        os.environ["CHROMA_COLLECTION"] = collection

    rag = RAGService()
    sup = Supervisor(rag)
    state: dict = {"question": question, "k": k}
    result = sup.run(question, state=state)

    sources = state.get("sources", [])
    search_type = state.get("search_type", "semantico")
    filters = state.get("applied_filters", {})

    title = f"Respuesta [{search_type.upper()}]"
    if filters:
        title += f" filtros={filters}"

    print(Panel.fit(result.message, title=title))
    print(Panel.fit(json.dumps([s.__dict__ for s in sources], ensure_ascii=False, indent=2), title="Sources"))


@app.command()
def filter_query(
    collection: Optional[str] = typer.Option(None, help="Nombre de colección (override)"),
    entidad_certificadora: Optional[str] = typer.Option(None, help="Filtrar por entidad certificadora (ej: AWS, Microsoft Azure)"),
    estado: Optional[str] = typer.Option(None, help="Filtrar por estado (Vigente, Vencida)"),
    nombre_participante: Optional[str] = typer.Option(None, help="Filtrar por nombre del participante"),
    un: Optional[str] = typer.Option(None, help="Filtrar por unidad de negocio (UN)"),
    activo: Optional[str] = typer.Option(None, help="Filtrar por activo (Activo, Inactivo)"),
):
    """
    Consulta directa a Chroma por filtros de metadata (sin LLM). Trae TODOS los registros que cumplan los filtros.
    """
    setup_logging()
    if collection:
        os.environ["CHROMA_COLLECTION"] = collection

    # Construir filtro
    conditions = {}
    if entidad_certificadora:
        conditions["entidad_certificadora"] = entidad_certificadora
    if estado:
        conditions["estado"] = estado
    if nombre_participante:
        conditions["nombre_participante"] = nombre_participante
    if un:
        conditions["un"] = un
    if activo:
        conditions["activo"] = activo

    if not conditions:
        print("[red]Debes especificar al menos un filtro.[/red]")
        raise typer.Exit(1)

    # Construir where clause para Chroma
    if len(conditions) == 1:
        where = {list(conditions.keys())[0]: list(conditions.values())[0]}
    else:
        where = {"$and": [{k: v} for k, v in conditions.items()]}

    rag = RAGService()
    sources = rag.retrieve_by_filter(where)

    rows = []
    for s in sources:
        m = s.metadata
        rows.append(
            f"{m.get('nombre_participante','?')} | {m.get('entidad_certificadora','?')} | "
            f"{m.get('nombre_certificacion','?')} | {m.get('estado','?')} | {m.get('fecha_expiracion','?')}"
        )

    result_text = f"Total registros encontrados: {len(sources)}\n\n"
    result_text += "\n".join(rows)
    print(Panel.fit(result_text, title=f"Resultados filtro: {conditions}"))


@app.command()
def agent(
    task: str = typer.Option(..., help="Tarea a resolver por el supervisor multiagente"),
    collection: Optional[str] = typer.Option(None, help="Nombre de colección (override)"),
    k: int = typer.Option(4, help="Top-k retrieval"),
):
    """
    Ejecuta supervisor (research -> writer).
    """
    setup_logging()
    if collection:
        os.environ["CHROMA_COLLECTION"] = collection

    rag = RAGService()
    sup = Supervisor(rag)
    result = sup.run(task, state={"k": k})

    print(Panel.fit(result.message, title="Respuesta (agente)"))


if __name__ == "__main__":
    app()
