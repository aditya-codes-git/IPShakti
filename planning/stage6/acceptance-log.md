# Stage 6 acceptance log

Updated: 9 December 2026  
Target: protected staging at https://ipshakti-staging.onrender.com/  
Production: unchanged.

## Automated staging checks

| Check | Result | Evidence |
|---|---|---|
| Protected staging gate | Passed | Local HTTP request received the expected 303 and staging cookie. Secret stayed local. |
| Runtime environment | Passed | `/api/health`: `environment=staging`, `status=running`. |
| Optional features | Passed | Voice input, TTS, label review and fact suggestions all enabled. |
| Answer stream | Passed | `verified_ndjson_v1`. |
| Retrieval profile | Passed | Cloudflare embeddings configured. |
| Chat tools | Passed | `search_rename_pin_v1`; search/rename controls found in deployed JS. |
| Speech jobs | Passed | Enabled; speech-job route marker found in deployed JS. |

These checks verify service configuration and delivered UI assets. They do not exercise signed-in answer generation.

## User acceptance still needed

No browser automation is used. Please sign in to staging and send this as a **new message**, so you see the latest translation prompt:

> Patent ya proprietary Ayurvedic dava ka matlab simple Hindi mein samjhao. Kya isse patent milna prove hota hai?

Check that the response:

1. Uses everyday, conversational Hindi.
2. Explains “patent or proprietary” without saying it means a patent was granted.
3. Preserves qualifications and the difference between a medicine label and patent ownership.
4. Shows relevant source cards and opens the official source.
5. Does not expose English fallback text or a translation-failed notice.

Record the request ID, answer language/status, sources and any confusing sentence. If it fails, capture the exact output and request ID; logs use safe diagnostic reason codes.

Then continue with one same-chat follow-up (“तो क्या इसका मतलब है कि दवा का पेटेंट है?”), a source-link check, one voice transcription with transcript editing, English read-aloud Stop/replay, and a label photo with one unreadable area. Do not treat synthetic-image tests as device acceptance.

## Not complete

- Signed-in deployed chat and voice checks: pending user interaction.
- Windows Chrome/Edge, Android Chrome and iPhone Safari checks: pending.
- Hindi/Marathi native/legal review: pending.
- Independent legal review and approved label-rule pack: pending.
- First-audible and full-playback latency percentiles: pending.
- Production promotion: not requested.
