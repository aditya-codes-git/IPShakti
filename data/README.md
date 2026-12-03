# Data and model artifacts

The runtime corpus is **17 selected passages from six documents and five authorities**. Full-document availability is separate from indexed coverage. The root [README](../README.md) lists the exact clauses and source-date limitations.

| Directory | Contents | Used at runtime? |
|---|---|---|
| `bootstrap/` | Original official PDFs and `manifest.json` describing acquisition/checksums. Includes material reserved for later work. | PDFs are used during preparation; only selected resulting passages support answers. |
| `raw/` | Downloaded source HTML retained for provenance. | Preparation input, not a live search index. |
| `processed/corpus.json` | Source metadata and the selected verbatim excerpts. | The source catalog reads this local file. |
| `processed/indexed-corpus.json` | Prepared excerpts plus 1,024-dimensional document vectors. | Administrative ingestion input; chat retrieval reads Supabase rows. |
| `models/bge-m3/<revision>/` | Pinned local BGE-M3 weights/tokenizer and checksum manifest. | Query embeddings load this snapshot on CPU. |

`processed/` and `models/` are ignored generated artifacts. They will not arrive in a normal Git checkout. Follow the root README preparation steps or obtain the exact checked artifacts from the team through an approved channel. Do not assume a populated shared Supabase project supplies the local model or source catalog.

Preparation sequence:

1. Acquire the required PCT, AYUSH and FSSAI originals under the exact filenames in the root README.
2. `fetch_corpus.py`: rebuild the patent/PCT base from source pages and the treaty PDF.
3. `expand_corpus.py`: add narrowly selected AYUSH/FSSAI excerpts and NBA FAQ 2. Manually transcribed PDF excerpts are protected by pinned file checksums.
4. `download_model.py`: obtain the pinned BGE-M3 snapshot and verify weights.
5. `prepare_corpus.py`: split overlong passages, add title/locator context for embeddings, and write the indexed corpus and model revision.
6. `ingest.py`: replace the configured release's chunks atomically in the private Supabase schema. Coordinate shared-database changes first.

Re-running only `fetch_corpus.py` resets the manifest to the original base; it does not preserve the three later authorities. Changes to source text require re-embedding and ingestion, not just editing the catalog. Check the local release, configured revision and database content stay aligned.

Public availability of a source does not by itself establish blanket redistribution rights. `technical_checked` is a provenance/extraction status, not legal review. The 2016 AYUSH compilation must not be represented as a complete current-law source.
