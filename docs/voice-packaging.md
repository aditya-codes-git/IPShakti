# Voice and packaging review

## Use it

| Control | Behaviour |
|---|---|
| Microphone | Record, stop, review/edit transcript, then press Send. Never sends automatically. |
| Speaker beside a reply | Read the verified reply; press Stop to interrupt. Press again to replay. |
| Composer speaker toggle | Automatically read replies to voice questions. Off by default. |
| Image button | Choose up to two label photos, extract text, correct details, confirm and review. Manual text entry also works. |
| Suggest details | Suggest explicitly stated product facts. Confirm or change every field before continuing. |
| Account settings | Save recording language, playback speed and device voice choices. |

Voice conversations are turn based. This is not continuous listening or a real-time telephone interface.

## Models and flow

| Work | Model/service |
|---|---|
| Audio transcription | Groq `whisper-large-v3-turbo` |
| Label-photo extraction | Groq `qwen/qwen3.8-27b` |
| Explicit product-fact suggestions | Groq `openai/gpt-oss-20b` |
| Legal retrieval and explanations | Existing Cloudflare BGE-M3, Supabase hybrid search, Nemotron/GPT-OSS routing and verification |
| Spoken replies | Groq Orpheus English only; Hindi/Marathi TTS disabled |

Typed and transcribed questions use the same verified answer pipeline. Transcription supports English, Hindi and Marathi, with an automatic language option. A transcript can be wrong: the user reviews it before sending.

Images produce editable observations, not legal evidence. The user confirms extracted wording, intended use and disease claims. The backend retrieves general rules separately from uploaded wording. Uploaded instructions cannot become retrieval instructions.

Food checks compare confirmed observations with selected Ayurveda Aahara disease-claim and dietary-warning rules. Medicine reviews provide historical AYUSH definition orientation. Other categories are marked outside the implemented food-label checks. No route certifies compliance, eligibility, ingredients, licences or complete labelling requirements.

Generated explanations still require source validation. If food-review prose fails validation but relevant provisions were retrieved, exact source excerpts can be displayed instead. This path is explicitly labelled **Source excerpts**, retains citation checks and never presents rejected prose as verified interpretation. Without suitable evidence, the app withholds the explanation.

## English Orpheus deployment

English read-aloud uses Groq `canopylabs/orpheus-v1-english`, voice `troy`, through authenticated `POST /api/media/speak`. The existing private `GROQ_API_KEY` stays on the backend. Optional `TTS_MODEL` and `TTS_VOICE` settings configure the provider. The Groq organization administrator must accept the model terms before use.

Orpheus accepts at most 200 characters per request. The frontend splits speech into sentence-oriented segments targeted below 190 characters. The server rejects longer segments and non-English language requests. No arbitrary model, voice, URL or user ID is accepted from the client.

One request is in flight per playback session, with at most two audio segments queued. Web Audio schedules WAV buffers for playback while the next segment loads. Provider delay can still cause pauses; the UI then shows preparation status. Stop aborts pending client requests and cancels queued sound. A request already received by Groq may still be processed and count toward quota. Completed segment audio is reused in a bounded 8 MiB per-account browser-memory cache; it is cleared on sign-out/app unmount.

No local inference model, worker or WASM runtime is shipped. Hindi/Marathi TTS and device speech synthesis are disabled; their read-aloud buttons are hidden and automatic speech applies only to English answers. Voice input and text answers remain multilingual. Provider quotas, access rules and account billing apply; this is not an unlimited-free speech guarantee.

## Limits and privacy

- Recording requires microphone permission, HTTPS and browser support. The UI stops at 60 seconds; uploads are capped at 5 MiB. The backend also rejects provider-reported durations above 65 seconds.
- Photos: JPEG/PNG/WebP, up to two. Browser source limit: 10 MB and 40 million pixels per photo; resized to at most 2,000 pixels per edge. Transmitted image limit: 2 MiB each, 6 MiB JSON request. Backend validates signatures, decoded pixels and format, then removes metadata.
- Two media jobs can run concurrently per backend process. Provider quotas and availability still apply. Media errors leave typed chat available.
- IPShakti stores confirmed text, selected facts and review results in account-owned saved turns. It does not save raw recordings or photos to its database or filesystem. Providers receive submitted media; their retention policies are separate.
- Playback reads only the answered claim paragraphs. It excludes status introductions, review cards, source sections, limitations panels and footer disclaimers. These remain visible on screen. Withheld/clarification messages are not spoken.

## Setup

Reuse the existing private `GROQ_API_KEY`; no browser API keys are introduced. Optional `SPEECH_MODEL`, `VISION_MODEL` and `FACTS_MODEL` settings default to the models above. Existing NVIDIA, Cloudflare, database and Supabase Auth settings remain required for their existing functions.

Apply `database/chat_history.sql` explicitly before deployment. Its additive `input_type` and `input_context` columns preserve old chats. Owner checks, RLS and deletion/export behaviour remain in place. No migration or ingestion runs during startup.

## Verification

- Full Python suite with database checks: **217 passed** before the final additional excerpt-fallback regression test. That test subsequently passed in the **22-test media suite**.
- Frontend build passed. Five Node tests cover preferences, native-language speech chunking, voice matching and withheld-answer playback.
- [Real-provider report](../planning/media-development.json): **4/4 passed**, using synthetic audio/photo/text with actual Whisper, Qwen, GPT-OSS-20B and the Cloudflare/Supabase answer pipeline. This is development-side provider verification, not a signed-in production browser test.
- Physical microphone permissions, mobile layout and playback interruption require device testing. No browser automation was used.

Orpheus update: the frontend build and four Node tests pass, including provider-size chunking, bounded prefetch, replay caching and cancellation. A real synthetic Orpheus request returned valid WAV audio in 1.64 seconds from the development environment after model terms acceptance. This is not a production browser latency guarantee. Backend tests cover authentication, English-only requests, length/extra-field rejection, the fixed provider payload and safe failure handling.

Commands:

```powershell
.venv\Scripts\python.exe -m pytest -q
npm run build --prefix frontend
npm run test:voice --prefix frontend
```

`scripts/check_media.py` performs real provider calls and consumes quota. Its report uses synthetic material; do not replace it with personal recordings or private packaging details in Git.
