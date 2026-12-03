FROM node:22-bookworm-slim AS frontend
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HUB_DISABLE_XET=1 \
    TOKENIZERS_PARALLELISM=false \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    EMBEDDING_BACKEND=lexical \
    EMBEDDING_MODEL=gemini-embedding-001 \
    EMBEDDING_REVISION=gemini-embedding-001-1024-retrieval-v1 \
    CORPUS_RELEASE=ipshakti-poc-2026-12-03-gemini-v1 \
    GROQ_MODEL=openai/gpt-oss-120b \
    GEMINI_MODEL=gemini-3.1-flash-lite \
    PORT=10000
WORKDIR /app
COPY deployment/requirements.txt requirements.txt
RUN pip install -r requirements.txt
COPY backend/ backend/
COPY deployment/corpus.json data/processed/corpus.json
COPY --from=frontend /web/dist frontend/dist/
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn backend.main:app --host 0.0.0.0 --port \"${PORT:-10000}\" --workers 1"]
