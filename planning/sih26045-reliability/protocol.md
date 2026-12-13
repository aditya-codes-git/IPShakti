Lock the blind set before changing generation. Use previous field trials for development. Score resolution, material scope and conditions, source entailment, language delivery, abstention and latency individually. No credit for an unrelated correct quotation or provider failure. Preserve the exact safety refusal boundary. Report retrieval separately from legally verified answers. Never select staging evidence as a result of a probe.

## Reproduction

Run from the repository root with the staging environment and the archived public snapshots. Each run requires a new output file. Local development requires the pinned ranker, sentence-transformers and an installed Ollama model. Only the initial ranker download requires network access in local mode.

```powershell
$folder = 'planning/sih26045-reliability'
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations "$folder/repeat.unverified.jsonl" --validation "$folder/unseen.json" --unverified-development --local-model qwen3:4b --rerank
.venv/Scripts/python.exe -B -m scripts.recheck_local_evaluation "$folder/repeat.unverified.jsonl"
```

## Trace key

These are engineering observations on synthetic prompts. No trace is a legal approval. The client runs ChatService directly. Timings exclude startup. Compare within each pair, since the local archive and staging base differ. Latencies include failures. Provider calls count response_headers entries. The generation entries include usage for the same calls.

* before and after cover three matched serving probes. Calls fell from 14 to 10. HTTP 429 responses fell from nine to four. The only returned comparison was incomplete.
* blind and ranked-host cover the same 12 turns against staging plus 1,182 unverified passages. Both returned two answers. Nine and ten turns respectively were unavailable. The hosted comparison cannot isolate retrieval effects.
* local, ranked and final cover those 12 turns on 1,524 isolated passages. The initial local run already includes prompt compression. Ranked is an intermediate experiment. Final is the last full paired run before subsequent routing, repair and verifier changes. No targeted replay counts toward its totals.
* In local versus final, the general copyright question moved from a special-case provision to the general classes of works. Both English label turns addressed the requested details. The GI response addressed origin in both runs. The access answer covered the basic consent principle but left out qualifications. The plant and mixed-asset answers became abstentions. Hindi improved but remained awkward. Marathi switched from Hindi to degraded Marathi. Neither translation earns full quality credit. The medical request was withheld in both.
* transfer-host and transfer-local contain six further turns. Hosting failed to deliver any substantive answers. The local run produced five, including one English fallback on Marathi and a renewal answer that exceeded its quotation. The latter fails the subsequent replay gate. Exact substring matching alone would have counted all five.
* repair and checked are diagnostic subsets. Checked includes both renewal phrasings. Use the question field to distinguish them. These subsets are development data.
* The last targeted replay returned the PCT amendment and plant registration criteria. Both trade mark phrasings abstained. Five of five displayed excerpts matched their original passages. The PCT answer was checked against [WIPO Article 19](https://www.wipo.int/en/web/pct-system/texts/articles/a19). The copyright assessment used [Copyright Office Chapter III](https://copyright.gov.in/Copyright_Act_1957/chapter_iii.html). The consent assessment used [Nagoya Protocol Article 6](https://www.cbd.int/abs/text/articles?sec=abs-06). These spot checks do not establish corpus currency or legal accuracy.
