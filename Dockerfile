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
