# Quick Start: Bedrock + AWS Deployment

Guía rápida para integrar Amazon Bedrock y desplegar en AWS.

---

## 1. Setup Local (Bedrock como LLM provider)

### Requisitos previos
- AWS Account con acceso a Bedrock
- AWS CLI configurado: `aws configure`
- Python 3.11+

### Pasos

#### 1.1 Clonar/actualizar el proyecto
```bash
cd ProyectoCertificaciones
git pull origin main
```

#### 1.2 Instalar dependencias actualizadas
```bash
pip install -U pip
pip install -e ".[dev]"
```

#### 1.3 Configurar `.env` para Bedrock

Copia `.env.example` a `.env` y actualiza:

```bash
cp .env.example .env
```

Edita `.env`:
```bash
# Provider
PROVIDER=bedrock

# Bedrock
BEDROCK_REGION=us-east-1
BEDROCK_MODEL_ID=anthropic.claude-3-sonnet-20240229-v1:0
BEDROCK_EMBEDDINGS_MODEL=amazon.titan-embed-text-v2:0
# BEDROCK_ACCESS_KEY=  # Deja en blanco si usas AWS profiles
# BEDROCK_SECRET_KEY=  # Deja en blanco si usas AWS profiles

# Resto igual que antes
CHROMA_PERSIST_DIR=storage/chroma
CHROMA_COLLECTION=default
```

#### 1.4 Verificar credenciales AWS

```bash
# Verifica que tus credenciales AWS estén configuradas
aws sts get-caller-identity

# Resultado esperado:
# {
#     "UserId": "AIDACKCEVSQ6C2EXAMPLE",
#     "Account": "123456789012",
#     "Arn": "arn:aws:iam::123456789012:user/tu-usuario"
# }
```

#### 1.5 Indexar datos

```bash
make index
# O manualmente:
python -m app.cli index --input_dir data/raw --collection default
```

#### 1.6 Probar RAG con Bedrock

```bash
make ask
# O manualmente:
python -m app.cli ask --question "¿De qué tratan estos documentos?" --collection default
```

---

## 2. API REST (FastAPI)

### 2.1 Ejecutar API localmente

```bash
# Opción 1: Modo desarrollo con auto-reload
make api-dev

# Opción 2: Producción
make api
```

La API estará disponible en: `http://localhost:8000`

### 2.2 Documentación interactiva

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### 2.3 Ejemplos de llamadas

#### Health check
```bash
curl http://localhost:8000/health
```

#### Consulta RAG
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "¿Cuáles son las certificaciones vigentes?",
    "k": 4,
    "collection": "default"
  }'
```

#### Tarea multiagente
```bash
curl -X POST http://localhost:8000/agent \
  -H "Content-Type: application/json" \
  -d '{
    "task": "Resume las certificaciones y cita fuentes",
    "k": 4,
    "collection": "default"
  }'
```

---

## 3. Containerización (Docker)

### 3.1 Build de imagen

```bash
make docker-build

# O manualmente:
docker build -t proyecto-certificaciones:latest .
```

### 3.2 Ejecutar contenedor

```bash
# Con credenciales AWS vía volume (recomendado local/dev)
make docker-run

# O manualmente:
docker run -it \
  -e PROVIDER=bedrock \
  -e AWS_REGION=us-east-1 \
  -e AWS_PROFILE=default \
  -v ~/.aws:/root/.aws:ro \
  -p 8000:8000 \
  proyecto-certificaciones:latest
```

### 3.3 Test dentro del contenedor

```bash
# Dentro del contenedor:
python -m app.cli ask --question "¿Cuáles son las certificaciones vigentes?"

# O acceder a la API:
curl http://localhost:8000/health
```

---

## 4. Despliegue en AWS Lambda

### 4.1 Crear paquete de deployment

```bash
make lambda-package

# Resultado: deployment.zip
```

### 4.2 Crear IAM Role para Lambda

En AWS Console o via CLI:

```bash
# Crear rol
aws iam create-role \
  --role-name proyecto-certificaciones-lambda-role \
  --assume-role-policy-document file://trust-policy.json

# trust-policy.json:
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

### 4.3 Adjuntar permisos de Bedrock + CloudWatch

```bash
# Crear policy
aws iam create-policy \
  --policy-name proyecto-certificaciones-policy \
  --policy-document file://policy.json

# policy.json:
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock-runtime:InvokeModel"
      ],
      "Resource": "arn:aws:bedrock:*:*:foundation-model/*"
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

# Adjuntar policy al rol
aws iam attach-role-policy \
  --role-name proyecto-certificaciones-lambda-role \
  --policy-arn arn:aws:iam::YOUR_ACCOUNT:policy/proyecto-certificaciones-policy
```

### 4.4 Crear función Lambda

```bash
aws lambda create-function \
  --function-name proyecto-certificaciones-api \
  --runtime python3.11 \
  --role arn:aws:iam::YOUR_ACCOUNT:role/proyecto-certificaciones-lambda-role \
  --handler app.lambda_handler.handler \
  --zip-file fileb://deployment.zip \
  --timeout 300 \
  --memory-size 512 \
  --environment "Variables={PROVIDER=bedrock,BEDROCK_REGION=us-east-1,CHROMA_PERSIST_DIR=/tmp/chroma}"
```

### 4.5 Crear API Gateway

```bash
# Crear API REST
aws apigateway create-rest-api \
  --name proyecto-certificaciones-api \
  --description "RAG + Multiagente API"

# Obtener ID de la API (guardalo)
API_ID=$(aws apigateway get-rest-apis --query 'items[?name==`proyecto-certificaciones-api`].id' --output text)

# Crear integración con Lambda
# (Este paso es más fácil desde AWS Console)
```

O usa AWS Console:
1. API Gateway → Create API → HTTP API
2. Integrations → Lambda → `proyecto-certificaciones-api`
3. Deploy → Stage: `prod`

---

## 5. Verificación de despliegue

### 5.1 Test de Lambda

```bash
# Invocar función Lambda
aws lambda invoke \
  --function-name proyecto-certificaciones-api \
  --payload '{"requestContext": {"http": {"method": "GET", "path": "/health"}}}' \
  response.json

cat response.json
```

### 5.2 Test de API Gateway

```bash
# Obtener URL de API Gateway
API_URL=$(aws apigateway get-stages --rest-api-id $API_ID --query 'item[0].invokeUrl' --output text)

# Test
curl $API_URL/health

# Consulta RAG
curl -X POST $API_URL/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuáles son las certificaciones vigentes?", "k": 4}'
```

---

## 6. Troubleshooting

### Error: "Dependencias de Bedrock no disponibles"
```bash
# Verifica que langchain-aws esté instalado
pip show langchain-aws

# Si no está, instala:
pip install langchain-aws boto3
```

### Error: "Unable to locate credentials"
```bash
# Verifica AWS config
aws sts get-caller-identity

# Si no funciona, configura:
aws configure
```

### Error: "AccessDeniedException" en Bedrock
```bash
# Verifica permisos IAM
aws iam get-role --role-name proyecto-certificaciones-lambda-role

# Verifica que Bedrock esté habilitado en tu región
aws bedrock list-foundation-models --region us-east-1
```

### Lambda timeout
- Aumenta timeout en settings: `--timeout 600`
- O reduce chunk_size en `.env`: `CHUNK_SIZE=300`

---

## 7. Próximos pasos

- [ ] Integrar Aurora/RDS para persistencia de Chroma
- [ ] Agregar S3 para almacenar índices pre-generados
- [ ] Setup CI/CD con GitHub Actions
- [ ] Monitoreo con CloudWatch + X-Ray
- [ ] Usar Bedrock Agents nativos (alternativa a LangChain)

---

## Recursos

- [AWS Bedrock Docs](https://docs.aws.amazon.com/bedrock/)
- [LangChain AWS](https://python.langchain.com/docs/integrations/llms/bedrock)
- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [Mangum (ASGI → Lambda)](https://mangum.io/)
