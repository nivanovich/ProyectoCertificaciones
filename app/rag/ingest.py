from __future__ import annotations

import glob
import os
from dataclasses import dataclass
from typing import Iterable, List

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

try:
    import openpyxl
except Exception:  # pragma: no cover
    openpyxl = None  # type: ignore

from app.settings import settings


@dataclass(frozen=True)
class IngestStats:
    files: int
    documents: int
    chunks: int


def _iter_files(input_dir: str) -> Iterable[str]:
    patterns = ["**/*.txt", "**/*.md", "**/*.pdf", "**/*.xlsx"]
    for p in patterns:
        yield from glob.glob(os.path.join(input_dir, p), recursive=True)


# Mapeo de nombres de columna originales a claves de metadata normalizadas (sin espacios ni caracteres especiales)
_CONSOLIDADO_COL_KEYS = [
    "num_empleado",
    "nombre_participante",
    "un",
    "ug",
    "categoria",
    "entidad_certificadora",
    "nivel",
    "nombre_certificacion",
    "fecha_obtencion",
    "fecha_expiracion",
    "flag_expiracion",
    "flag_renovacion",
    "fecha_ultima_renovacion",
    "fecha_expiracion_renovacion",
    "duracion_meses",
    "estado",
    "obtencion",
    "obtencion_2",
    "en_registro_automatizado",
    "vinculacion_cuenta_ntt",
    "en_registro_alianzas",
    "activo",
    "hyperscalers_u_otro",
    "id",
]


def _xlsx_to_documents(path: str) -> List[Document]:
    if openpyxl is None:
        raise RuntimeError("Falta openpyxl. Instala dependencias o ejecuta: pip install openpyxl")

    wb = openpyxl.load_workbook(path, data_only=True)
    docs: List[Document] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue

        # Para la hoja Consolidado usamos metadata estructurada por columna
        is_consolidado = sheet_name == "Consolidado"

        for idx, row in enumerate(rows, start=1):
            values = ["" if v is None else str(v) for v in row]
            text = " | ".join(values).strip()
            if not text:
                continue

            base_meta = {"source": path, "type": "xlsx", "sheet": sheet_name, "row": idx}

            if is_consolidado and idx > 1:  # saltar fila de encabezados
                # Agregar cada columna como campo de metadata
                col_keys = _CONSOLIDADO_COL_KEYS
                for i, key in enumerate(col_keys):
                    if i < len(values):
                        val = values[i].strip()
                        if val:
                            base_meta[key] = val

            docs.append(
                Document(
                    page_content=text,
                    metadata=base_meta,
                )
            )

    return docs


def load_documents(input_dir: str):
    docs = []
    for path in _iter_files(input_dir):
        ext = os.path.splitext(path)[1].lower()
        if ext in {".txt", ".md"}:
            docs.extend(TextLoader(path, encoding="utf-8").load())
        elif ext == ".pdf":
            docs.extend(PyPDFLoader(path).load())
        elif ext == ".xlsx":
            docs.extend(_xlsx_to_documents(path))
    return docs


def split_documents(documents) -> List:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    return splitter.split_documents(documents)


def ingest_directory(input_dir: str):
    documents = load_documents(input_dir)
    # Los documentos xlsx ya son filas individuales: no aplicar chunking para preservar metadatos
    xlsx_docs = [d for d in documents if d.metadata.get("type") == "xlsx"]
    other_docs = [d for d in documents if d.metadata.get("type") != "xlsx"]
    chunks = split_documents(other_docs) + xlsx_docs
    return chunks, IngestStats(files=len(list(_iter_files(input_dir))), documents=len(documents), chunks=len(chunks))
