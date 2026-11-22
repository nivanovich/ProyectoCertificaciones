# ProyectoCertificaciones — Base LangChain RAG + Multiagente

Este repo contiene un scaffold mínimo en Python para construir una solución **RAG** con **LangChain** y una **orquestación multiagente** simple.

## Requisitos
- Python 3.11+ (recomendado)
- (Opcional) `make`

## Setup rápido

### 1) Crear y activar entorno
En Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

En CMD:

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

### 2) Instalar dependencias

```bash
pip install -U pip
pip install -e ".[dev]"
```

### 3) Configurar variables de entorno

Copia `.env.example` a `.env` y completa tu proveedor:

```bash
copy .env.example .env
```

### 4) Indexar documentos de ejemplo

```bash
python -m app.cli index --input_dir data/raw --collection default
```

### 5) Probar RAG (demo)

```bash
python -m app.cli ask --collection default --question "¿De qué tratan estos documentos?"
```

### 6) Demo multiagente

```bash
python -m app.cli agent --collection default --task "Resume el contenido y cita fuentes"
```

## Carpetas
- `app/`: código fuente (settings, ingesta, RAG, agentes, CLI)
- `data/raw/`: documentos de entrada (ejemplos)
- `storage/`: persistencia local del vector store (Chroma)
- `logs/`: logs (si se configura)

## Notas
- Por defecto se usa **Chroma** local persistente en `storage/chroma/`.
- El proveedor LLM/embeddings se configura vía `.env`.
