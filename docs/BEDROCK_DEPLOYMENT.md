# Integración con Amazon Bedrock + Despliegue en AWS

Este documento describe cómo:
1. Integrar **Bedrock** como proveedor de LLM/embeddings (reemplazando OpenAI)
2. Desplegar la app completa en **AWS** (Lambda + RDS/Aurora + S3 + SageMaker Embeddings o Bedrock)
3. Exponer la API REST para consumo

---

## 1. Fase 1: Integración Local con Bedrock (LLM + Embeddings)

### 1.1 Dependencias

Agrega a `pyproject.toml`:

```toml
"langchain-aws>=0.1.0",           # Para Bedrock
"boto3>=1.34.0",                  # AWS SDK
```

Actualiza e instala:
```bash
pip install -U pip
pip install -e ".[dev]"
```

### 1.2 Configurar `Settings` para Bedrock

Edita `app/settings.py` y agrega variables de Bedrock:

```python
# Bedrock
bedrock_region: str = "us-east-1"
bedrock_model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"  # Claude 3 Sonnet
bedrock_embeddings_model: str = "amazon.titan-embed-text-v2:0"    # Titan Embeddings
bedrock_access_key: str = ""  # Si no usas IAM role
bedrock_secret_key: str = ""
```

### 1.3 Actualizar `app/llm/provider.py`

```python
def get_llm_and_embeddings() -> LLMAndEmbeddings:
    provider = settings.provider.lower().strip()

    if provider == "openai":
        # ... código existente ...

    elif provider == "bedrock":
        try:
            from langchain_aws import BedrockLLM
            from langchain_aws.embeddings import BedrockEmbeddings
        except ImportError:
            raise RuntimeError(
                "Dependencias de Bedrock no disponibles. Instala 'langchain-aws'."
            )

        # Configurar cliente Bedrock
        bedrock_kwargs = {
            "region_name": settings.bedrock_region,
        }
        if settings.bedrock_access_key and settings.bedrock_secret_key:
            bedrock_kwargs.update({
                "aws_access_key_id": settings.bedrock_access_key,
                "aws_secret_access_key": settings.bedrock_secret_key,
            })
        # Si no proporcionas credenciales, se usan las del perfil IAM local

        llm = BedrockLLM(
            model_id=settings.bedrock_model_id,
            model_kwargs={"temperature": 0},
            region_name=settings.bedrock_region,
            credentials_profile_name=None,  # Usa credenciales por defecto (IAM role en Lambda)
        )

        embeddings = BedrockEmbeddings(
            model_id=settings.bedrock_embeddings_model,
            region_name=settings.bedrock_region,
        )

        return LLMAndEmbeddings(llm=llm, embeddings=embeddings)

    raise ValueError(f"PROVIDER no soportado: {settings.provider!r}")
```

### 1.4 Actualizar `.env.example`

```bash
# Provider
PROVIDER=bedrock

# Bedrock Configuration
BEDROCK_REGION=us-east-1
BEDROCK_MODEL_ID=anthropic.claude-3-sonnet-20240229-v1:0
BEDROCK_EMBEDDINGS_MODEL=amazon.titan-embed-text-v2:0
# BEDROCK_ACCESS_KEY=  # Opcional, si no usas IAM role
# BEDROCK_SECRET_KEY=  # Opcional, si no usas IAM role
```

### 1.5 Test local con Bedrock

```bash
# Configurar credenciales AWS (asume que tienes ~/.aws/credentials)
# O exporta variables de entorno:
# export AWS_PROFILE=default
# export AWS_REGION=us-east-1

# Actualiza .env
cp .env.example .env
# Edita .env: PROVIDER=bedrock

# Indexar
python -m app.cli index --input_dir data/raw --collection default

# Consultar
python -m app.cli ask --question "¿Cuáles son las certificaciones vigentes?" --collection default
```

---

## 2. Fase 2: API REST (FastAPI)

### 2.1 Agregar dependencias

```toml
"fastapi>=0.109.0",
"uvicorn[standard]>=0.27.0",
"httpx>=0.25.0",
```

### 2.2 Crear `app/api/routes.py`

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.rag.service import RAGService
from app.agents.supervisor import Supervisor
from app.logging_config import setup_logging

setup_logging()

router = APIRouter()

# Instancias globales (compartidas)
_rag_service = None
_supervisor = None

def get_rag_service():
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service

def get_supervisor():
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
        import os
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
        import os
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
```

### 2.3 Crear `app/api/main.py`

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router

app = FastAPI(
    title="ProyectoCertificaciones RAG API",
    description="API REST para RAG + Multiagente con LangChain",
    version="0.1.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rutas
app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### 2.4 Test local

```bash
# Instala FastAPI
pip install fastapi uvicorn

# Ejecuta API
python -m app.api.main

# En otra terminal, test:
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuáles son las certificaciones vigentes?", "k": 4}'
```

---

## 3. Fase 3: Containerización (Docker)

### 3.1 Crear `Dockerfile`

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Copiar requirements
COPY pyproject.toml .

# Instalar dependencias
RUN pip install -U pip && \
    pip install -e ".[dev]"

# Copiar código
COPY . .

# Exponer puerto
EXPOSE 8000

# Comando por defecto: API
CMD ["python", "-m", "app.api.main"]
```

### 3.2 Crear `.dockerignore`

```
.git
.gitignore
.venv
__pycache__
*.pyc
.pytest_cache
storage/
logs/
.env
.DS_Store
*.egg-info
```

### 3.3 Build & test local

```bash
docker build -t proyecto-certificaciones:latest .

# Test (con Bedrock credenciales vía -e)
docker run -it \
  -e AWS_PROFILE=default \
  -e AWS_REGION=us-east-1 \
  -e PROVIDER=bedrock \
  -v ~/.aws:/root/.aws:ro \
  -p 8000:8000 \
  proyecto-certificaciones:latest
```

---

## 4. Fase 4: Despliegue en AWS

### 4.1 Opciones

#### **A) Lambda + API Gateway + RDS/Aurora** (Recomendado para esta app)
- API Gateway expone endpoints REST
- Lambda ejecuta la app (FastAPI via Mangum)
- RDS/Aurora para estado (sesiones, historiales)
- S3 para datos/logs
- CloudWatch para logging

#### **B) ECS/Fargate** (Si necesitas más control/recursos)
- Contenedor Fargate siempre activo
- Load Balancer (ALB) enfrente
- RDS/Aurora para estado
- ECR para imagen Docker

#### **C) AppRunner** (Más simple, menos control)
- Despliegue directo de imagen Docker
- Auto-scaling out-of-box
- Menos configuración

### 4.2 Setup de IAM y credenciales

Crea un **IAM Role** para Lambda/ECS con permisos:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock-runtime:InvokeModel"
      ],
      "Resource": "arn:aws:bedrock:us-east-1::foundation-model/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::tu-bucket/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    }
  ]
}
```

### 4.3 Desplegable en Lambda (Mangum)

Instala adapter:
```bash
pip install mangum
```

Crea `app/lambda_handler.py`:

```python
from mangum import Mangum
from app.api.main import app

handler = Mangum(app)
```

Package para Lambda:
```bash
pip install -t package -e ".[dev]"
cp -r app package/
cp app/lambda_handler.py package/
cd package && zip -r ../deployment.zip . && cd ..
```

Sube a Lambda vía AWS Console o CLI:
```bash
aws lambda create-function \
  --function-name proyecto-certificaciones-api \
  --runtime python3.11 \
  --role arn:aws:iam::YOUR_ACCOUNT:role/lambda-bedrock-role \
  --handler app.lambda_handler.handler \
  --zip-file fileb://deployment.zip \
  --timeout 300 \
  --memory-size 512 \
  --environment "Variables={PROVIDER=bedrock,BEDROCK_REGION=us-east-1}"
```

### 4.4 Setup de Chroma en S3 / Aurora

Para persistencia distribuida, dos opciones:

**A) Chroma + S3** (Simple)
- Indexa con `chroma_persist_dir="/tmp/chroma"` localmente
- Sube a S3 después del indexado:

```python
# En Lambda, después de ingest:
import boto3
s3 = boto3.client('s3')
s3.upload_file('/tmp/chroma/...', 'tu-bucket', 'chroma/...')
```

**B) PgVector (PostgreSQL/Aurora)** (Mejor para producción)
- Reemplaza Chroma con `langchain_community.vectorstores.PgVector`
- Configurar Aurora Serverless v2

```python
# app/rag/vectorstore.py (alternativa)
from langchain_community.vectorstores import PgVector

def get_vectorstore(embeddings):
    connection_string = settings.postgres_url
    return PgVector.from_documents(
        documents=docs,
        embedding=embeddings,
        connection_string=connection_string,
        collection_name=settings.chroma_collection,
    )
```

Agrega a `.env`:
```
POSTGRES_URL=postgresql://user:pass@aurora-endpoint:5432/certificaciones
```

### 4.5 CI/CD con GitHub Actions (opcional)

Crea `.github/workflows/deploy.yml`:

```yaml
name: Deploy to AWS

on:
  push:
    branches: [ main ]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1
      
      - name: Build Docker image
        run: docker build -t proyecto-certificaciones:${{ github.sha }} .
      
      - name: Push to ECR
        run: |
          aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin ${{ secrets.ECR_REGISTRY }}
          docker tag proyecto-certificaciones:${{ github.sha }} ${{ secrets.ECR_REGISTRY }}/proyecto-certificaciones:latest
          docker push ${{ secrets.ECR_REGISTRY }}/proyecto-certificaciones:latest
      
      - name: Deploy to ECS
        run: |
          aws ecs update-service --cluster produccion --service api --force-new-deployment
```

---

## 5. Sumario: Checklist de Despliegue

- [ ] **Fase 1**: Integrar Bedrock localmente (LLM + embeddings)
  - [ ] Actualizar `pyproject
