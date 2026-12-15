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
    EMBEDDING_BACKEND=cloudflare \
    EMBEDDING_MODEL=@cf/baai/bge-m3 \
    EMBEDDING_REVISION=cloudflare-bge-m3-normalized-1024-v1 \
    CORPUS_RELEASE=ipshakti-phase1-2026-12-07-cloudflare-v1 \
    GROQ_MODEL=openai/gpt-oss-120b \
    GEMINI_MODEL=gemini-3.1-flash-lite \
    PORT=10000
WORKDIR /app
COPY deployment/requirements.txt requirements.txt
RUN pip install -r requirements.txt
COPY backend/ backend/
COPY deployment/corpus.json data/processed/corpus.json
COPY deployment/phase1-corpus.json deployment/phase1-corpus.json
COPY deployment/source-pdfs.json deployment/source-pdfs.json
COPY deployment/source-pdfs/ deployment/source-pdfs/
COPY data/bootstrap/*.pdf data/bootstrap/
COPY deployment/review-sources.json deployment/review-sources.json
COPY --from=frontend /web/dist frontend/dist/
RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn backend.main:app --host 0.0.0.0 --port \"${PORT:-10000}\" --workers 1"]

FROM runtime AS staging
COPY deployment/staging-answer-rebuild.npz deployment/staging-answer-rebuild.npz

FROM runtime AS production
COPY deployment/staging-answer-rebuild.npz deployment/staging-answer-rebuild.npz
ENV PRODUCTION_ANSWER_PROOF=true PRODUCTION_PUBLIC_ARCHIVE=true
