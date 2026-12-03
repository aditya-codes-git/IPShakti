from threading import Lock
from pathlib import Path
import math

import httpx

from .config import Settings

HOSTED_MODEL = 'gemini-embedding-001'
HOSTED_REVISION = 'gemini-embedding-001-1024-retrieval-v1'
HOSTED_RELEASE = 'ipshakti-poc-2026-12-03-gemini-v1'


class HostedEmbedder:
    """Low-memory deployment path; never mix these vectors with BGE-M3."""
    def __init__(self, settings: Settings):
        if (settings.embedding_model, settings.embedding_revision, settings.corpus_release) != (HOSTED_MODEL, HOSTED_REVISION, HOSTED_RELEASE):
            raise ValueError('Hosted embedding model/revision/release do not match the prepared index.')
        self.settings = settings
        self._model = None
        self.ready = False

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
    if settings.embedding_backend == 'lexical':
        return LexicalRetriever()
    return HostedEmbedder(settings) if settings.embedding_backend == 'gemini' else Embedder(settings)


class LexicalRetriever:
    """Free-host retrieval uses PostgreSQL text ranking without a runtime model."""
    _model = None
    ready = True

    def encode(self, texts: list[str]) -> list[None]:
        return [None for _ in texts]


class Embedder:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._model = None
        self._lock = Lock()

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
