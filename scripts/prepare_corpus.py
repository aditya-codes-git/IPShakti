"""Pin BGE-M3, validate extraction, split long provisions, then embed offline."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('HF_HUB_DISABLE_XET', '1')

from dotenv import set_key
from huggingface_hub import model_info
from sentence_transformers import SentenceTransformer
from backend.config import Settings


def split_to_fit(text, tokenizer, max_tokens=900):
    """No silent embedding truncation. Overlapping chunks retain their parent locator."""
    words = text.split()
    pieces, start = [], 0
    while start < len(words):
        end = min(start + 550, len(words))
        while len(tokenizer(' '.join(words[start:end]))['input_ids']) > max_tokens:
            end -= 40
            if end <= start:
                raise ValueError('Could not split provision into valid model input.')
        pieces.append(' '.join(words[start:end]))
        if end == len(words):
            break
        start = max(start + 1, end - 70)
    return pieces


def main():
    settings = Settings()
    corpus_path = ROOT / 'data' / 'processed' / 'corpus.json'
    corpus = json.loads(corpus_path.read_text(encoding='utf-8'))
    pinned_local = Path(settings.model_cache_dir) / 'bge-m3' / '5617a9f61b028005a4858fdac845db406aefb181'
    revision = settings.embedding_revision or ('5617a9f61b028005a4858fdac845db406aefb181' if (pinned_local / 'download-manifest.json').exists() else model_info(settings.embedding_model).sha)
    if not re.fullmatch(r'[a-f0-9]{40}', revision):
        raise ValueError('Expected an immutable Hugging Face model commit.')
    print(f'Loading {settings.embedding_model} at {revision}', flush=True)
    local = Path(settings.model_cache_dir) / 'bge-m3' / revision
    model = SentenceTransformer(str(local) if (local / 'download-manifest.json').exists() else settings.embedding_model, revision=revision,
                                cache_folder=settings.model_cache_dir, device='cpu', trust_remote_code=False)
    model.max_seq_length = 1024
    chunks = []
    sources = {s['id']: s for s in corpus['sources']}
    for original in corpus['chunks']:
        if len(original['text']) < 40:
            raise ValueError('Suspiciously short extracted provision.')
        for i, piece in enumerate(split_to_fit(original['text'], model.tokenizer)):
            chunks.append({**original, 'id': original['id'] + f'-{i+1}', 'text': piece})
    # Short clauses lack their governing Act/article context. Include the title and
    # pinpoint in the embedding, while preserving verbatim text separately for citations.
    embedding_texts = [sources[c['source_id']]['title'] + '\n' + c['locator'] + '\n' + c['text'] for c in chunks]
    if any(len(model.tokenizer(text)['input_ids']) > 1024 for text in embedding_texts):
        raise ValueError('Title/context would truncate an embedding input; split it further.')
    vectors = model.encode(embedding_texts, batch_size=4, normalize_embeddings=True, show_progress_bar=True)
    if vectors.shape != (len(chunks), 1024):
        raise ValueError('Unexpected vector shape.')
    corpus.update(chunks=[{**c, 'embedding': v.tolist()} for c, v in zip(chunks, vectors)],
                  embedding_model=settings.embedding_model, embedding_revision=revision,
                  embedding_format='title-locator-body-v1')
    (ROOT / 'data' / 'processed' / 'indexed-corpus.json').write_text(json.dumps(corpus, ensure_ascii=False), encoding='utf-8')
    env = ROOT / '.env'
    if not env.exists():
        env.write_text((ROOT / '.env.example').read_text(encoding='utf-8'), encoding='utf-8')
    set_key(str(env), 'EMBEDDING_REVISION', revision)
    print(f'Embedded {len(chunks)} passages; model revision saved in .env. No database changes made.')


if __name__ == '__main__':
    main()
