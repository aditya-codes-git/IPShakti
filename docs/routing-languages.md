# Difficulty routing and languages

## Model selection

| Question | First model |
|---|---|
| One-topic definitions and explanations | NVIDIA Nemotron 3.5 Lightning 30B A3B |
| Comparisons, multiple legal topics or statutory provisions | Groq GPT-OSS-120B |
| Conditional, product-specific or long/multipart questions | Groq GPT-OSS-120B |

`backend/model_routing.py` contains deterministic, versioned heuristics. They are transparent routing rules, not a calibrated difficulty classifier or proof one model is always better. Routing costs no extra model request.

- A normal question starts on Nemotron; complex questions start on GPT-OSS. Invalid answers can recover in either direction after bounded correction.
- Capacity, timeout/network, upstream HTTP and malformed responses can switch providers. Outbound provider authentication/configuration errors are recorded and can use the alternate; application user authentication is unchanged.
- One complete provider attempt owns generation, citation verification and source-support checking. No unchecked text is streamed to the user.
- An unsupported complex answer can still be withheld. Choosing GPT-OSS does not expand the source corpus or guarantee an answer.
- See [generation recovery](generation-recovery.md) for explicit partial answers, safety-refusal handling, request bounds and final regression evidence. Historical results below describe earlier versions.

## Languages

| Feature | Implementation |
|---|---|
| Supported languages | English, Hindi, Marathi. Auto matches the question or its explicit language request. |
| Mixed/romanized input | Hindi/Marathi cues trigger model-assisted normalization, including Hinglish and romanized Marathi. Detection is best effort; explicit language selection overrides output choice. |
| Semantic search | BGE-M3 embeds the original native/mixed question against the existing English document vectors. |
| Scope and keyword search | A constrained English translation feeds the existing scope checks and PostgreSQL English full-text search. |
| Reasoning | The selected model generates an English, source-grounded explanation; original quote and support checks run unchanged. |
| Native answer | Explanatory fields are translated and audited for source support, translation fidelity and correct language. |
| Original evidence | Quotes, evidence IDs, URLs, PDFs and provenance remain unchanged, in the source language. |
| Clarification | Product questions/options and standard status messages support Hindi/Marathi. Most navigation/account chrome stays English. |
| Persistence | The selected language is saved per turn; account preferences can set the default. Changing language invalidates an identical-turn answer cache. |

Flow: **native question → English normalization for routing/keywords + original-language BGE-M3 vector → hybrid search → selected model → verified English answer → checked translation → display**.

GPT-OSS is preferred for language work because Lightning's published supported-language list does not include Hindi/Marathi. Nemotron remains the normal-question reasoning model. No new model service or API credential is introduced.

## Failure and resource behaviour

- English-to-English requests make no normalization or translation call.
- Native/mixed input normally adds one normalization call. Native output adds one translation and one combined fidelity/source-support audit.
- Invalid translation JSON has at most one format correction. Capacity/timeouts can try the other configured provider once. No unlimited retries or new app rate cap.
- Translation cannot change claim numbers or statutory pinpoints. Natural reordering is allowed. Negations, qualifications, meaning and correct language are checked by a fallible model audit.
- Failed translation keeps the verified English answer and displays a native-language explanation of that fallback. It is labelled `translation_unavailable` and can be retried.
- Failed question normalization stops the pipeline safely, rather than applying English-only regexes directly to an unprocessed native question.
- Cloudflare embedding failures still use PostgreSQL text search, now with the English normalized query. If translation is also unavailable, the app cannot promise native-language retrieval.
- No corpus duplication, re-embedding or local model RAM increase is needed. Native requests consume more LLM quota and can take longer. Existing provider quotas still apply.

## Evidence and limits

- Tests cover both first-choice models, both capacity directions, one-way quality escalation, native/mixed detection, original-language embedding, English scope checks, unsafe translation rejection, preserved references, readable Unicode requests and saved-language cache behaviour.
- Real-provider native checks: [Hindi](../planning/routing-language-hindi-development.json), [Marathi](../planning/routing-language-marathi-development.json). These used real Cloudflare, Supabase, Groq and NVIDIA from local code without writing user chats.
- A [Marathi-only vector query](../planning/native-vector-check.json) retrieved English Section 3(p) at rank 3 with similarity 0.5486, above the 0.35 semantic threshold. This proves semantic matching occurred without English query keywords; it is not a comprehensive retrieval-accuracy benchmark.
- Validation gates: 193 tests passed with rollback-only database checks enabled before the final quality-escalation addition. The subsequent full non-database suite passed 183 tests with 11 database tests skipped. Focused routing/translation checks cover the final escalation and reference-normalization changes.
- [Exploratory baseline](../planning/routing-language-development.json) retains earlier failures. It exposed Unicode escaping, numerical reordering and format issues. It is not a final all-pass report; complex cross-framework explanations also showed the existing support-check abstention behaviour.
- A model-assisted translation audit is not independent legal or linguistic certification. Broader language coverage and professional translation review remain future work.

### Verify yourself

The answer footer shows **Nemotron** or **GPT-OSS 120B**. Browser Console logs `[IPShakti model routing]`; backend logs `answer_routing_complete`, without prompts/credentials.

Check `routing.preferred_provider`, `routing.used_provider`, `routing.difficulty`, `capacity_fallback`, `quality_escalation`, `language`, `language_status`, plus retrieval mode/dimensions. `translated_checked` means translation checks passed; `translation_unavailable` explicitly means English fallback.

```powershell
.\.venv\Scripts\python.exe scripts/check_routing_languages.py --case marathi
```

This performs real inference. Run targeted cases to avoid unnecessary API usage. Production HTTP configuration/bundle checks do not prove every account's signed-in UI flow; no browser automation is used.

References: [BGE-M3 model card](https://huggingface.co/BAAI/bge-m3), [Cloudflare BGE-M3](https://developers.cloudflare.com/workers-ai/models/bge-m3/), [Lightning model card](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/modelcard).
