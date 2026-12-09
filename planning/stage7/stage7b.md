# Stage 7B: language and database recovery

## Changes

- A rejected translation fidelity check gets one correction against the original checked prose, followed by another mandatory audit. Persistent rejection keeps the checked English fallback. Verifier HTTP failures do not trigger redrafting. Existing shape correction and the total 12-call/90-second request bounds remain.
- The dedicated language account defaults to `openai/gpt-oss-20b`, configurable through `GROQ_LANGUAGE_MODEL`. Complex legal generation still uses GPT-OSS 120B. No new key is required. Without a dedicated language key, the existing language-model profile is preserved.
- Auto language selection preserves explicit header/prompt choices, matches Roman versus Devanagari Hindi, and uses two distinct native Hindi/Marathi grammatical markers to correct observed planner mistakes. This is a guard against the recorded errors, not a universal language-identification guarantee.
- The DB pool warms one connection on deployed startup, checks connection health at checkout, allows 15 seconds for checkout versus 10 seconds for connection establishment, retains a maximum of three connections, and bounds its internal wait queue to eight. This is a resource bound, not an application token/RPM cap. Health checks add a DB round trip.
- Database availability failures return safe retryable JSON/503 before streaming, or an unavailable answer with a database-specific reason during retrieval. Writes are never blindly retried. Users are told to reopen chats to check saved state after uncertain connection failures.

## Evidence

- Final backend suite: **419 passed, 29 skipped**. Database opt-in was off; earlier database security checks remain separately recorded.
- New regression checks cover one fidelity correction, persistent rejection, explicit-language precedence, native Hindi/Marathi confusion, safe DB timeout responses and pool configuration.
- `database-recovery-check.json`: closed only this local test process's client connection, then verified replacement and the same 342 eligible passages. No database writes. This does not prove every possible Supabase outage recoverable.
- Separate live local pipeline runs passed Hinglish, Marathi, Hindi and the English three-turn follow-up chain after targeted fixes, with citations/quotes and expected languages checked. Reports retain failed earlier runs, including the Marathi/Hindi misclassifications. Passing cases occurred across successive code revisions; they are not represented as a single final production acceptance run.
- A superseded mixed-language run was stopped when a 120B translation audit timed out; its partial terminal output is not counted as a complete acceptance report.

These are local code checks against staging sources/providers. Signed-in deployed inference, native/legal approval, concurrency capacity and physical speech latency remain separate gates. Provider quotas and outages can still produce a clearly labelled fallback. Production remains unchanged.

## Staging release

Live app commit `c338a05955036041555f83c45fdb1d919a1302a1`, deployment `dep-dccnf16q1p3s738p7b0g`. Protected health confirms the dedicated language account and GPT-OSS 20B language model; deployed readiness reads 342 eligible passages. See `stage7b-deployment.json`. Full pipeline checks above were local real-provider checks, not signed-in deployed inference. Production unchanged.
