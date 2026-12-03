# Render deployment

The root Dockerfile builds the frontend and Python API together. It downloads the existing pinned BGE-M3 snapshot during the image build and includes the selected public corpus metadata in `corpus.json`. Runtime does not fetch new legal sources, re-embed documents, or write to Supabase.

The published snapshot must match the existing Supabase release and embedding revision. Update it from `data/processed/corpus.json` only when intentionally releasing a reviewed corpus. This file has source excerpts/metadata only, not vectors or credentials.

Runtime secrets are `DATABASE_URL`, `GROQ_API_KEY`, and `GEMINI_API_KEY`, configured through Render environment variables. Never place secrets in Docker ARGs, image layers or the repository. The Docker build excludes `.env` and the local model/cache directories.

The process binds `0.0.0.0:$PORT` with one worker. Model weights live in the image, so no paid persistent disk is required. `/api/health` checks process/configuration; a successful chat and `/api/readiness` must also be checked after deployment to verify the database/model/provider path.

Compute selection is pending measured memory requirements and user cost approval. The 512 MB free/starter plans cannot be assumed to support this CPU model. Keep Supabase as the existing external database; do not provision a second database on Render.
