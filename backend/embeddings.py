from threading import Lock
from pathlib import Path
import math

import httpx

from .config import Settings
from .telemetry import observed
from .corpus_profiles import PHASE1_RELEASE

HOSTED_MODEL = 'gemini-embedding-001'
HOSTED_REVISION = 'gemini-embedding-001-1024-retrieval-v1'
HOSTED_RELEASE = 'ipshakti-poc-2026-12-03-gemini-v1'
CF_MODEL = '@cf/baai/bge-m3'
CF_REVISION = 'cloudflare-bge-m3-normalized-1024-v1'
CF_RELEASE = 'ipshakti-poc-2026-12-03-cloudflare-v1'


class CloudflareEmbedder:
    """Isolated Cloudflare index: never compare vectors across embedding profiles."""
    def __init__(self, settings: Settings):
        if ((settings.embedding_model, settings.embedding_revision) != (CF_MODEL, CF_REVISION)
                or settings.corpus_release not in (CF_RELEASE, PHASE1_RELEASE)):
            raise ValueError('Cloudflare embedding profile does not match the prepared index.')
        self.settings = settings
        self._model = None
        self.ready = False

    @observed('embedding')
    def encode(self, texts: list[str]) -> list[list[float]]:
        self.ready = False
        if not self.settings.cloudflare_account_id or not self.settings.cloudflare_api_token:
            raise RuntimeError('Cloudflare embeddings are not configured.')
        with httpx.Client(timeout=httpx.Timeout(12, connect=5)) as client:
            response = client.post(
                f'https://api.cloudflare.com/client/v4/accounts/{self.settings.cloudflare_account_id}/ai/run/{CF_MODEL}',
                headers={'Authorization': f'Bearer {self.settings.cloudflare_api_token}'}, json={'text': texts})
            response.raise_for_status()
            body = response.json()
        if body.get('success') is not True:
            raise ValueError('Cloudflare rejected the embedding request.')
        vectors = body.get('result', {}).get('data', [])
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise ValueError('Invalid Cloudflare embedding count.')
        normalized = []
        for vector in vectors:
            if not isinstance(vector, list) or len(vector) != 1024 or not all(type(v) in (int, float) and math.isfinite(v) for v in vector):
                raise ValueError('Invalid Cloudflare embedding dimensions or values.')
            norm = math.sqrt(sum(v * v for v in vector))
            if norm == 0:
                raise ValueError('Zero Cloudflare embedding.')
            normalized.append([v / norm for v in vector])
        self.ready = True
        return normalized


class HostedEmbedder:
    """Low-memory deployment path; never mix these vectors with BGE-M3."""
    def __init__(self, settings: Settings):
        if (settings.embedding_model, settings.embedding_revision, settings.corpus_release) != (HOSTED_MODEL, HOSTED_REVISION, HOSTED_RELEASE):
            raise ValueError('Hosted embedding model/revision/release do not match the prepared index.')
        self.settings = settings
        self._model = None
        self.ready = False

    @observed('embedding')
    def encode(self, texts: list[str]) -> list[list[float]]:
        return self.embed(texts, 'RETRIEVAL_QUERY')

    def embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        if not self.settings.gemini_api_key:
            raise RuntimeError('Hosted embeddings need the Gemini API key.')
        vectors = []
        with httpx.Client(timeout=httpx.Timeout(25, connect=10)) as client:
            for text in texts:
                response = client.post(
                    f'https://generativelanguage.googleapis.com/v1beta/models/{HOSTED_MODEL}:embedContent',
                    headers={'x-goog-api-key': self.settings.gemini_api_key},
                    json={'model': f'models/{HOSTED_MODEL}', 'content': {'parts': [{'text': text}]},
                          'taskType': task_type, 'outputDimensionality': 1024})
                response.raise_for_status()
                vector = response.json().get('embedding', {}).get('values', [])
                if len(vector) != 1024 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vector):
                    raise ValueError('Invalid hosted embedding dimensions or values.')
                norm = math.sqrt(sum(v * v for v in vector))
                if norm == 0:
                    raise ValueError('Zero hosted embedding.')
                vectors.append([v / norm for v in vector])
        self.ready = True
        return vectors


def create_embedder(settings: Settings):
    if settings.embedding_backend == 'cloudflare':
        return CloudflareEmbedder(settings)
    if settings.embedding_backend == 'lexical':
        return LexicalRetriever()
    return HostedEmbedder(settings) if settings.embedding_backend == 'gemini' else Embedder(settings)


class LexicalRetriever:
    """Free-host retrieval uses PostgreSQL text ranking without a runtime model."""
    _model = None
    ready = True

    @observed('embedding')
    def encode(self, texts: list[str]) -> list[None]:
        return [None for _ in texts]


class Embedder:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._model = None
        self._lock = Lock()

    @observed('embedding')
    def encode(self, texts: list[str]) -> list[list[float]]:
        if not self.settings.embedding_revision:
            raise RuntimeError('Embedding revision is not pinned. Prepare the corpus first.')
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer
                local = Path(self.settings.model_cache_dir) / 'bge-m3' / self.settings.embedding_revision
                self._model = SentenceTransformer(
                    str(local) if local.exists() else self.settings.embedding_model,
                    revision=self.settings.embedding_revision,
                    cache_folder=self.settings.model_cache_dir,
                    device='cpu',
                    trust_remote_code=False,
                    local_files_only=True,
                )
                self._model.max_seq_length = 1024
            vectors = self._model.encode(texts, batch_size=4, normalize_embeddings=True, show_progress_bar=False)
        if vectors.shape[1] != 1024:
            raise RuntimeError('Unexpected embedding dimension; do not mix models.')
        return vectors.tolist()
