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
| Spoken replies | Kokoro-JS English on-device; Hindi/Marathi browser/device speech synthesis; no paid TTS API |

Typed and transcribed questions use the same verified answer pipeline. Transcription supports English, Hindi and Marathi, with an automatic language option. A transcript can be wrong: the user reviews it before sending.

Images produce editable observations, not legal evidence. The user confirms extracted wording, intended use and disease claims. The backend retrieves general rules separately from uploaded wording. Uploaded instructions cannot become retrieval instructions.

Food checks compare confirmed observations with selected Ayurveda Aahara disease-claim and dietary-warning rules. Medicine reviews provide historical AYUSH definition orientation. Other categories are marked outside the implemented food-label checks. No route certifies compliance, eligibility, ingredients, licences or complete labelling requirements.

Generated explanations still require source validation. If food-review prose fails validation but relevant provisions were retrieved, exact source excerpts can be displayed instead. This path is explicitly labelled **Source excerpts**, retains citation checks and never presents rejected prose as verified interpretation. Without suitable evidence, the app withholds the explanation.

## Kokoro browser deployment

English read-aloud uses `kokoro-js`, `onnx-community/Kokoro-82M-v1.0-ONNX` and `af_heart`. A Web Worker loads the model on playback request. It probes WebGPU and uses fp32 GPU inference where available, falling back to q8 single-thread WASM if GPU setup or inference fails. GPU weights require a larger initial download. Render serves frontend assets, not model inference. Model files download from Hugging Face and may be cached by the browser. No English answer text goes to a TTS server.

The worker/model stay warm across completed replies, Stop and new conversations until the app unmounts, a generation error occurs or the page reloads. Stop cancels sound immediately and invalidates the generation ID; an in-flight inference may finish before processing cancellation. Cancelled audio cannot enter a later reply. Sign-out/app unmount terminates the worker and clears private in-memory audio.

Completed audio has a bounded 12 MiB in-memory replay cache keyed by exact spoken text and speed. A matching replay avoids inference; large replies above that limit are not cached. Smaller first segments reduce time to first audio. Web Audio schedules generated buffers while the next segment runs. When playback catches up, the UI reports generation instead of claiming it is still reading. Logs report backend, segment generation time and audio duration without text. Loading has a 180-second inactivity deadline; each generation step has a 45-second deadline. Timeout cancels playback and releases the worker instead of hanging indefinitely.

CPU generation can still be slower than real time, especially on older phones. GPU availability, first download speed and memory determine latency; this does not guarantee instant audio on every device.

The Docker frontend build skips unused ONNX Node CUDA downloads. Its final runtime contains only static frontend assets and the existing Python backend. Native inference packages do not run in Render. Dependency overrides pin patched `sharp` and `tar` build dependencies; the release dependency audit reported zero vulnerabilities.

The installed Kokoro-JS implementation exposes English voices only. The full upstream model’s Hindi support does not imply Hindi support in this JavaScript package. Hindi and Marathi retain explicitly labelled device voices; no English voice is substituted. Their quality still depends on the device.

## Limits and privacy

- Recording requires microphone permission, HTTPS and browser support. The UI stops at 60 seconds; uploads are capped at 5 MiB. The backend also rejects provider-reported durations above 65 seconds.
- Photos: JPEG/PNG/WebP, up to two. Browser source limit: 10 MB and 40 million pixels per photo; resized to at most 2,000 pixels per edge. Transmitted image limit: 2 MiB each, 6 MiB JSON request. Backend validates signatures, decoded pixels and format, then removes metadata.
- Two media jobs can run concurrently per backend process. Provider quotas and availability still apply. Media errors leave typed chat available.
- IPShakti stores confirmed text, selected facts and review results in account-owned saved turns. It does not save raw recordings or photos to its database or filesystem. Providers receive submitted media; their retention policies are separate.
- Available playback voices depend on the browser/OS. A missing Hindi/Marathi voice produces a clear message; the app does not substitute an English voice. Some device speech services may use a network connection.
- Orpheus is not enabled. Browser playback avoids adding another quota-dependent API and supports installed language voices.
- Playback includes answer limitations. It does not read source URLs or unsupported claims from withheld answers.

## Setup

Reuse the existing private `GROQ_API_KEY`; no browser API keys are introduced. Optional `SPEECH_MODEL`, `VISION_MODEL` and `FACTS_MODEL` settings default to the models above. Existing NVIDIA, Cloudflare, database and Supabase Auth settings remain required for their existing functions.

Apply `database/chat_history.sql` explicitly before deployment. Its additive `input_type` and `input_context` columns preserve old chats. Owner checks, RLS and deletion/export behaviour remain in place. No migration or ingestion runs during startup.

## Verification

- Full Python suite with database checks: **217 passed** before the final additional excerpt-fallback regression test. That test subsequently passed in the **22-test media suite**.
- Frontend build passed. Five Node tests cover preferences, native-language speech chunking, voice matching and withheld-answer playback.
- [Real-provider report](../planning/media-development.json): **4/4 passed**, using synthetic audio/photo/text with actual Whisper, Qwen, GPT-OSS-20B and the Cloudflare/Supabase answer pipeline. This is development-side provider verification, not a signed-in production browser test.
- Physical microphone permissions, device voices, mobile layout and playback interruption require device testing. No browser automation was used.

Kokoro update: frontend production build and seven Node tests passed, including warm-worker reuse, cached replay, bounded generation timeout, buffer-underrun status, Stop cancellation, stale worker-message rejection and sentence-chunk wording preservation. These are mocked playback lifecycle tests, not proof of real browser inference speed or listening quality. Actual device speech and first-download behaviour still need user testing.

Commands:

```powershell
.venv\Scripts\python.exe -m pytest -q
npm run build --prefix frontend
npm run test:voice --prefix frontend
```

`scripts/check_media.py` performs real provider calls and consumes quota. Its report uses synthetic material; do not replace it with personal recordings or private packaging details in Git.
