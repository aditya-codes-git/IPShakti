from threading import Lock
from pathlib import Path

from .config import Settings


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
