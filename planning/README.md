# Planning and verification records

Start with the root [README](../README.md) for implemented features, setup and present limits. Files here are plans or saved development results, not automatic live readiness signals.

New production-readiness work: [Stage 1 setup and checks](stage1/README.md), [capability registry](stage1/capabilities.json), and [security/operations register](stage1/security-and-operations.md). Read Stage 1's final evidence for execution and deployment status. The older `stage1-status.json` below describes the earlier POC stage, not this new production-readiness stage.

| File | Status and purpose |
|---|---|
| `poc-demo-questions.md` | Demonstration prompts and the exact evidence boundary for each authority. |
| `source-inventory.json` | Acquisition backlog for the larger product. A listed source family is not necessarily downloaded, indexed, current or legally reviewed. |
| `implementation-plan.txt` | Original design proposal. Its initial status and broader proposed workflows are historical, not current implementation claims. |
| `evaluation-seed.jsonl` | Draft evaluation cases; not an independently reviewed legal benchmark. |
| `stage1-status.json` | Saved implementation/check summary. Read the scope and historical notes; process readiness resets on restart. |
| `retrieval-live.json` | Recorded 11/11 development retrieval checks against Supabase. Expected provision in top three; not answer-accuracy certification. |
| `groq-primary-live.json` | Recorded 3/3 real Groq generation/support cases using public excerpts and mocked retrieval. |
| `gemini-fallback-live.json` | Successful real Gemini case after an injected Groq timeout. An earlier Gemini attempt timed out; the successful retry is not a reliability guarantee. |
| `archive/` | Older runs, failures, baselines, superseded provider direction and UI snapshots. Retained for traceability. |

Diagnostic scripts write fresh reports into this directory when explicitly run. Those reports can replace previous snapshots. Report filenames alone do not prove that a check ran against the current code.

The latest response-reveal/stagger and jurisdiction-placement work was compiled and handed over for manual testing. Cleanup did not run new behavioral or paid-provider checks.
