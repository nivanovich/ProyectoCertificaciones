.PHONY: install dev lint test index ask agent api api-dev docker-build docker-run lambda-package clean

install:
\tpython -m pip install -U pip
\tpip install -e ".[dev]"

dev:
\tpip install -e .

lint:
\truff check .

test:
\tpytest -q

index:
\tpython -m app.cli index --input_dir data/raw --collection default

ask:
\tpython -m app.cli ask --collection default --question "¿De qué tratan estos documentos?"

agent:
\tpython -m app.cli agent --collection default --task "Resume el contenido y cita fuentes"

# API (FastAPI)
api:
\tpython -m app.api.main

api-dev:
\tuvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000

# Docker
docker-build:
\tdocker build -t proyecto-certificaciones:latest .

docker-run:
\tdocker run -it -e PROVIDER=bedrock -e AWS_PROFILE=default -v ~/.aws:/root/.aws:ro -p 8000:8000 proyecto-certificaciones:latest

# Lambda
lambda-package:
\tmkdir -p deployment && \
\tpip install -t deployment -e ".[dev]" && \
\tcp -r app deployment/ && \
\tcp app/lambda_handler.py deployment/ && \
\tcd deployment && zip -r ../deployment.zip . && cd .. && \
\trm -rf deployment && \
\techo "Deployment package created: deployment.zip"

clean:
\trmdir /s /q storage 2>nul || exit 0
\trmdir /s /q .pytest_cache 2>nul || exit 0
\trmdir /s /q .ruff_cache 2>nul || exit 0
\trmdir /s /q deployment 2>nul || exit 0
\tdel /q deployment.zip 2>nul || exit 0
