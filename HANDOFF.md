# IPShakti Handoff

**For the next agent continuing this project**  
**Updated:** 9 December 2026  
**Repository:** `D:\Projects\IPShakti`  
**Branch:** `codex/stage1-foundation`

## Product

IPShakti is an Ayurveda intellectual-property and regulatory guidance assistant. It is designed to retrieve selected official sources, explain them conversationally, cite the supporting passages, preserve uncertainty, and avoid claiming to provide legal advice or certify a product.

The original challenge came from the Srujana AI competition. The user now considers this a continuing production-oriented product effort, not a POC-only chatbot. Keep deployments conservative: staging first; production promotion only when explicitly requested.

## Current state

Latest code commit: `4f28ab5130d628422f01fb0fa29e4221a466c801` (`fix: use conversational language in Hindi explanations`). It is pushed to `codex/stage1-foundation` and live on Render staging at <https://ipshakti-staging.onrender.com/>.

The preceding feature release is `da9af1167454468eadb889f28ece1a9e20de3c1b`; Hindi translation recovery is `c1297a6e7994601e44e8ec497b8134ef8db5a504`. Production at <https://ipshakti.onrender.com/> was not changed. Staging’s current health configuration has voice input, English TTS, label review and fact suggestions enabled; Cloudflare embeddings, verified NDJSON response streaming, conversation tools and label regions are active.

The latest user reported that Hindi was too formal and difficult. The translation prompt now requests everyday conversational Hindi, short sentences, familiar words, and brief explanations of unavoidable technical terms. It explicitly requires preserving each legal condition, exception, uncertainty, citation and statutory name. Focused tests passed before this final prompt-only adjustment; Render reports the deployment live. No new provider replay was recorded after that prompt wording change.

## Architecture

- **Frontend:** React, TypeScript, Vite, Framer Motion and Radix/shadcn-style UI primitives. Dark/light monochrome themes, responsive chat, saved conversation sidebar.
- **API:** FastAPI, Python 3.12.
- **Authentication:** Supabase Auth; Google sign-in and email/password flows. Chat data is account-owned and protected by row-level security.
- **Database:** Supabase PostgreSQL, including `ipshakti` schema, source documents/passages, vectors and saved chats.
- **Embeddings:** Cloudflare Workers AI `@cf/baai/bge-m3`, 1,024-dimensional normalized vectors. Local developer profile can load BGE-M3 on CPU (about 2 GiB); free Render’s 512 MiB limit is why hosted Cloudflare inference is used.
- **Retrieval:** Supabase PostgreSQL vector similarity plus PostgreSQL full-text search, fused through hybrid/RRF retrieval. If Cloudflare embedding fails or is exhausted, text search remains available. Database failure is an error, not a silent empty answer.
- **Answer models:** NVIDIA Nemotron 3.5 Lightning 30B A3B for ordinary questions; Groq GPT-OSS 120B for complex questions. Bounded provider fallback, correction and source-support checking apply. Groq GPT-OSS also performs language work. Groq GPT-OSS 20B suggests explicit product facts.
- **Language:** English, Hindi and Marathi questions and answers. Original source quotes and statutory pinpoints remain intact. Native/legal review remains outstanding. English TTS only.
- **Voice:** Groq Whisper Large v3 Turbo transcribes voice; user reviews/edit transcript before send. Groq Orpheus English speaks answer claims. No local Kokoro model. Raw audio/photos are transient; confirmed text and review output can be saved with a turn.
- **Packaging:** Groq Qwen vision model extracts label text and proposed photo regions. User confirms extracted facts. Findings are source guidance, not compliance certification.
- **Runtime:** Docker image serves the React app and FastAPI on Render. Production and staging use separate Supabase projects.

## Shipped interaction and reliability features

- Persistent conversations, generated titles, search, manual rename, pin/unpin, reopen and delete.
- Short follow-ups such as “why” are accepted by the DB and API.
- Verified NDJSON progress stream reports real stages; it does not stream unverified legal prose. Final response is stored and checked before display.
- Source-cache hits and speech sessions recheck source eligibility, including revocations.
- Microphone start/stop, level meter, permission deadline, 60-second cap, 5 MiB cap, cancellation and disconnect recovery. Transcript uncertainty is shown; no automatic sending.
- Speech jobs are tied to an owned completed server answer/version. Capabilities use request headers. Memory-only audio has expiry and size limits; Stop cancels in-flight playback work.
- Label-photo observations connect text to proposed image regions. Unreadable text is unknown, not treated as missing from the actual label. Printed licenses are never claimed verified.
- Accessible labels, keyboard handling, reduced-motion support and responsive layouts are implemented; no WCAG certification has been completed.
- Answer language is selected in the header. A conversational Hindi translation prompt was added in commit `4f28ab5`.

## Data scope and legal limits

The current selected release contains **342 passages** from **12 distinct source documents / 5 authorities**. The broader Phase 1 collection has **6,453 candidate passages**; these are not all included in the active release. Full PDFs/pages are linked but not fully indexed. Do not describe this as exhaustive legal coverage.

The source-review interface distinguishes technical extraction review from legal approval. Some candidate sources/tables require further review. The label checks are not an independently approved rule pack. Do not represent database ingestion or a source badge as legal validation.

## Important Hindi issue and diagnosis

A user asked in an existing conversation, “Explain it in simple Hindi.” The saved English answer was source-backed, but the output began with a translation failure notice and then showed complex legal English. Render logs for that answer showed `translation_unavailable` at stage `translation`; subsequent reproduction found malformed Groq structured output (HTTP 400 `json_validate_failed`) and validation failures in fallback output. The app correctly preserved the checked English answer rather than show an unchecked Hindi claim, but this was poor UX.

The previous fix added one bounded correction for malformed/truncated/wrong-count/claim-integrity output per provider, an exact output-count schema, more audit output tokens (1,200 vs 300), and safe diagnostic reason codes. Live replay of the same saved answer passed Hindi and Marathi with Groq alone, preserving claims, quotes, citations and evidence. After that, the user requested less formal Hindi. Prompt now asks for familiar everyday terms and short explanations without dropping legal caveats.

Important remaining UX gap: saved answer remains English after a successful new translation release; retry that old turn or send a new Hindi prompt. Longer-term consider translating all explanatory strings consistently, including headings/coverage UI, without translating source quotes or legal pinpoints.

## Deployment and credentials

- Staging Render service: `srv-dcbsdb3rjlhs73ciq1lg`, workspace `tea-d8oei4urnols73cvh1f0`, Free plan, branch `codex/stage1-foundation`, auto-deploy off. Use Render MCP or approved API tools. A deploy must target the staging service.
- Production Render service: `srv-dc8jr3om7kps73djt0ag`, branch `main`. Do not change unless user requests production promotion.
- Staging Supabase project ref: `raduqtmoskgtedxikbgp`.
- Production Supabase project ref: `xommarllszldagpeeija`.
- Private `.env.staging` and `.env` exist locally and are ignored. Never print, commit, or copy their secrets into documentation. Do not reuse production DB for staging.
- User explicitly prohibited browser automation. Do not use browser/CUA. Use API/CLI, tests and synthetic HTTP checks.
- Existing provider credentials may be shared between local staging tests and the provider accounts; this uses their shared quotas. No paid Render resource was authorized.

## Key files

- `backend/service.py`: routing, answer pipeline, normalization/localization calls.
- `backend/languages.py`: English normalization, Hindi/Marathi translation and integrity checks.
- `backend/generation.py`: provider requests, source support audit, prompt/output handling.
- `backend/conversations.py`: owned saved chats, answer processing stream, cache validation.
- `backend/repository.py`: Supabase retrieval and evidence eligibility.
- `backend/speech_jobs.py`, `backend/media.py`: owned answer voice and media.
- `backend/label_review.py`, `backend/models.py`: packaging review and answer schema.
- `backend/progress.py`, `backend/telemetry.py`: observed stages and safe metrics.
- `frontend/src/App.tsx`: app wiring; `frontend/src/components/chat-answer.tsx`: answer display.
- `frontend/src/lib/answer-stream.ts`, `chat-history.ts`, `voice-recorder.ts`, `orpheus-player.ts`: client engines.
- `database/`, `supabase/migrations/`: schema and additive migrations. Never run an unreviewed migration on production.
- `planning/stage5/README.md`: detailed feature and engineering evidence.
- `planning/stage5/acceptance-matrix.md`: physical-device and external reviewer gates.
- `planning/stage5/deployment-check.json`: staging deployment verification.
- `planning/stage5/translation-repair-check.json`: Hindi/Marathi provider-replay evidence.

## Verification already performed

Before the Hindi style-only prompt change:

- Full backend suite: 411 passed (one deprecation warning).
- Frontend voice/stream suite: 16 passed.
- Frontend production build passed.
- Real provider conversation check: 9/9.
- Real provider voice/label/fact media check: 6/6.
- Hindi translation repair: same stored answer replayed in Hindi and Marathi; both passed, including Groq-only.
- Translation repair and adjacent language/context/dialogue checks: 84 passed; generation/verification recovery: 65 passed.
- Latest style prompt targeted tests: `tests/test_routing_languages.py`, 46 passed, before deployment.
- Staging health and flags checked; unauthorized chat/speech access returned 401; invalid speech capability returned 404.

These do not establish signed-in deployed answer inference, real microphone/speaker behavior on devices, native speaker quality, legal correctness, or acoustic latency percentiles.

## Still pending / next steps

1. User should try a **new** Hindi answer on staging. Example: “Patent ya proprietary Ayurvedic dava ka matlab simple Hindi mein samjhao. Kya isse patent milna prove hota hai?” Check tone, meaning, conditions, citations, source PDF and retry.
2. If wording still sounds formal, adjust language prompt and glossary terms in `backend/languages.py`. Keep original English source quotes/pinpoints unchanged and rerun language tests. Avoid making unchecked translations visible.
3. Run signed-in deployed staging acceptance for a fresh English/Hindi/Marathi query, one conversational follow-up, retry, source links, voice record/transcript and English TTS if user permits signed-in testing via normal user action. Do not claim tests the user physically performs.
4. Complete Windows Chrome/Edge, Android Chrome, iPhone Safari acceptance matrix. Record actual browser/device versions, failures and request IDs.
5. Arrange independent legal review and Hindi/Marathi native/legal review. Select an approved label rule pack before presenting packaging checks as a formal checklist.
6. Measure real first-audible/full-playback percentiles on representative devices/networks; one local provider round trip does not prove them.
7. Only then plan a production promotion. Production is untouched.

## Handoff rules

- State clearly what was verified locally, by staging API, by providers, or by a physical person. Never merge these categories.
- Never label the product fully market-ready based on test results alone. Independent legal review and device acceptance remain pending.
- Do not hard-code app coverage as an exhaustive fixed-question list. Keep conversational flow; retrieve/verify where legal claims arise, and answer ordinary follow-ups naturally.
- Follow existing source/citation safeguards. Never create legal conclusions unsupported by currently eligible passages.
- Before another Render env update, remember it triggers a deploy. Current flags are already on; avoid unnecessary rebuilds.
- Keep the user informed concisely. The user prefers direct, brief communication and is sensitive to wasteful token use.
