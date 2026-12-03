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
    MODEL_CACHE_DIR=/app/data/models \
    EMBEDDING_MODEL=BAAI/bge-m3 \
    EMBEDDING_REVISION=5617a9f61b028005a4858fdac845db406aefb181 \
    CORPUS_RELEASE=ipshakti-poc-2026-12-03 \
    GROQ_MODEL=openai/gpt-oss-120b \
    GEMINI_MODEL=gemini-3.1-flash-lite \
    PORT=10000
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.lock.txt ./
RUN pip install torch==2.6.0+cpu --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r requirements.lock.txt
# The immutable model snapshot is baked into the image, never downloaded at startup.
# This step needs no database/API credentials and does not ingest or change Supabase.
COPY scripts/download_model.py scripts/download_model.py
RUN python scripts/download_model.py
COPY backend/ backend/
COPY deployment/corpus.json data/processed/corpus.json
COPY --from=frontend /web/dist frontend/dist/
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn backend.main:app --host 0.0.0.0 --port \"${PORT:-10000}\" --workers 1"]
