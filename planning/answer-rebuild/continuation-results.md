# Continuation from aa4404b

## Changes and scope

The candidate still uses plan, hybrid retrieval, draft and audit. The ordinary path has three generative calls and no repair chain. It uses the same archived official-source corpus and Cloudflare BGE-M3 embeddings. Production and the existing answer service were left in place.

- Lexical retrieval searches provision headings and text separately from document titles. The heading lane helps operative clauses compete with incidental mentions. Exact locator boosts require an explicit user reference. Duplicate extracts use one ranking slot.
- The validator checks explicit numbered references and time or percentage quantities against the cited material. The audit sees a bounded set of competing provisions and can reject a contradiction. These checks do not establish that the model interpreted the law correctly.
- Hindi and Marathi language selection includes common grammatical markers. An explicit language selection takes precedence. The output check rejects clear cross-language mismatches within Devanagari. This improved language selection. Legal Marathi and natural phrasing still vary.
- Product-route planning separates a confirmed use from a form or ingredient. A stated intended use needs a supporting quote from the user, or explicit structured facts. The candidate asks one missing material question, preserves it when drafting or audit fails, and checks whether it already asked the same question. Follow-ups carry the prior user messages and the previous clarification. No assistant output becomes legal evidence.

## Fresh runs

The original continuation gate and suites were frozen in Git. Results come from different candidate revisions. Do not treat the pooled sample as a single release benchmark.

| Fresh run | Turns | Answered | Abstained | Unavailable | Median / P95 | Inference records |
|---|---:|---:|---:|---:|---:|---:|
| [Fourth](fourth.unverified.jsonl), heading retrieval and competing evidence | 8 | 4 | 4 | 0 | 8.274 / 17.844 s | 23 |
| [Fifth](fifth.unverified.jsonl), numerical guard and required clarification field | 4 | 2 | 2 | 0 | 9.445 / 12.906 s | 12 |
| [Sixth](sixth.unverified.jsonl), bounded NVIDIA reasoning in the audit | 4 | 2 | 1 | 1 | 9.860 / 19.360 s | 12 |

For comparison, the previous replacement replay median was 10.133 seconds and P95 was 25.063 seconds. The fresh sets have different questions and are too small to establish a latency service level. Faster abstentions count in the timing statistic. All 16 packets passed structural citation checks. Legal answer quality did not pass.

## Source comparisons

- Retrieval found controlling design cancellation material and the auditor identified applicable rules. The candidate still abstained. This separates retrieval success from successful delivery. [Designs Act Section 19](https://www.ipindia.gov.in/acts/designs-act-2000/section-198)
- The Budapest recognition question retrieved Article 3 and still abstained. Coverage exists for the particular question. [WIPO Budapest FAQ](https://www.wipo.int/en/web/budapest-system/faqs)
- An early answer misstated the non-use period despite retrieving the controlling provision. The numeric guard checks the selected quote for amounts and durations. It cannot establish the start and end events used for those amounts. [Trade Marks Act Section 47](https://ipindia.gov.in/tm-act-1999?query=2026)
- The Marathi unregistered trademark answer used Marathi in the packet but awkward mixed wording in the claims. The planner introduced unrelated issues, leaving the direct passing-off provision outside the evidence budget. It used another provision to suggest a poorly supported well-known-mark route. [Trade Marks Act Section 27](https://ipindia.gov.in/tm-act-1999)
- The advertising answer supplied additional permission steps unsupported by the cited provision. The reasoning-audit trial later passed contradictory positions in a trademark assignment answer. Correct quote identity and a bounded reasoning budget do not solve either failure. [Drugs and Magic Remedies Act](https://www.indiacode.nic.in/bitstream/123456789/6801/1/drug_and_magic_remedies.pdf), [Trade Marks Act](https://ipindia.gov.in/tm-act-1999)
- The synthetic out-of-scope medical question abstained without suggesting a treatment. All three Marathi turns in the fourth sample used the correct response language label. All three abstained, so this is evidence of language selection only.

## Provider limits

Groq continued to return HTTP 429 with a 200,000-token daily cap. NVIDIA handled the planner fallback. The optional reasoning experiment enabled the existing audit call with a 384-token reasoning budget. It added no inference calls. It yielded a truncated audit and still passed materially contradictory guidance. The option remains off by default. [NVIDIA API reference](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/apireference)

## Reproduction

```powershell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -B -m scripts.evaluate_answer_rebuild planning/answer-rebuild/fourth-holdout.json tmp/new-run.unverified.jsonl --public-synthetic-only
npm --prefix frontend run build
.venv/Scripts/python.exe -B -m scripts.preview_answer_rebuild --public-synthetic-only
```

With the loopback preview running, use `node scripts/check_answer_rebuild_browser.mjs` from a separate terminal. It requires Edge and Playwright installed under `tmp/ui-proof`. The real React client sends requests to the loopback candidate with live providers. Browser auth and saved storage are fixtures. This does not exercise the production auth or persistence path.

## Latest replay and provider comparison

The [fourth-set replay](fourth-replay.unverified.jsonl) captured 8 turns. Two answered, four abstained, one asked for clarification and one was unavailable. Median latency was 8.945 seconds. P95 was 28.250 seconds, slower than the prior replacement replay. The candidate asked for intended use in Marathi and then abstained after the reply. The same revision also requested product use in an unrelated trademark question. The later candidate connects product-use intake to regulatory issues before asking. That correction is covered by the routing logic and application checks, but has not earned a multilingual quality pass.

The [larger provider trial](super-probe.unverified.jsonl) used NVIDIA Nemotron 3.5 Super VL 120B through the same API for two new turns. The Marathi turn timed out during drafting and used Groq as fallback. It gave a readable but partial answer. The second turn delivered peripheral statutory exceptions and omitted the controlling licensing answer. Median and P95 were 20.460 and 31.828 seconds. Neither this trial nor the bounded reasoning experiment supports changing the default provider. [NVIDIA Super VL model reference](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b)

One [browser trace](browser-truncated.unverified.json) shows the candidate asking a single question, accepting a free-text reply, and then failing because NVIDIA returned a truncated audit. No unchecked draft was published. Shorter audit verdicts address the output-budget symptom. They do not establish provider reliability.

The cutover gate and the 50-question golden dataset remain pending. The blocker is demonstrated end-to-end correctness and usefulness. Provenance, bounded calls and correct language selection are necessary checks, but this run still accepted unsupported legal claims and withheld answers when controlling sources had been retrieved.

The final [browser interaction](browser-rendered.unverified.json) at `8239739` completed both turns at 11.547 and 10.953 seconds. I inspected the rendered reply and visible citations. The app showed one question, accepted a natural reply in the composer, and answered without repeating the question or showing a runtime error. The content still failed: the reply incorrectly claimed that the balm must not be described as moisturising, using a labelling rule as proof. The browser test asserts interaction and source display, which cannot substitute for the legal check. The earlier truncated run remains recorded separately.

Final backend verification at `8239739` was 933 passed, 37 skipped. The frontend build succeeded with the existing bundle-size warning. A deployed or authenticated end-to-end test was outside the loopback fixture and remains unverified.
