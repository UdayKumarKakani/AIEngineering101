# The Acme Support Copilot API in a container.
#   docker build -t acme-copilot .
#   docker run --env-file ../../.env -p 8000:8000 acme-copilot
# Build the knowledge-base index first (EMBEDDINGS_BACKEND=api python -m app.rag.ingest): it ships inside the image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    ENVIRONMENT=production EMBEDDINGS_BACKEND=api USE_RERANKER=false STATE_DIR=/app/var
WORKDIR /app

# Dependencies first: this layer is cached until requirements.prod.txt changes
COPY requirements.prod.txt .
RUN pip install -r requirements.prod.txt

# Never run as root; the app writes its SQLite files and memories to STATE_DIR only
RUN useradd --create-home appuser && mkdir -p /app/var && chown appuser /app/var
COPY --chown=appuser app/ app/
COPY --chown=appuser data/seed.json data/seed.json
COPY --chown=appuser index/ index/
COPY --chown=appuser worker.py .

ARG GIT_SHA=dev
ENV GIT_SHA=${GIT_SHA}
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\", \"8000\")}/health')"
# Render sets $PORT; Azure Container Apps uses the target port you configure (8000). Bind 0.0.0.0, not localhost.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
