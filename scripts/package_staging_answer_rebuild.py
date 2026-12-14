"""Package the existing pinned development corpus and its already cached vectors."""
import argparse
import json
from pathlib import Path

import numpy as np

from backend.answering.corpus import archived_passages, cached_vectors
from backend.embeddings import CF_MODEL, CF_REVISION


class CacheOnly:
    def encode(self, _):
        raise ValueError("Development vector cache is incomplete. No embedding requests were made.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.cache.is_file() or args.output.exists():
        parser.error("Use an existing cache and a new output file")
    passages = list(archived_passages())
    if len(passages) != 1524 or len({p.topic for p in passages}) != 23:
        raise ValueError("The package does not match the approved development snapshot size")
    vectors = cached_vectors(passages, CacheOnly(), args.cache)
    catalog = json.dumps({"embedding_model": CF_MODEL, "embedding_revision": CF_REVISION,
                          "passages": [{"topic": p.topic, "evidence": p.evidence.model_dump(mode="json")}
                                       for p in passages]}, ensure_ascii=False, separators=(",", ":")).encode()
    with args.output.open("xb") as output:
        np.savez_compressed(output, catalog=np.frombuffer(catalog, dtype=np.uint8), vectors=vectors)


if __name__ == "__main__":
    main()
