# Inference and answer baseline, 14 December 2026

Starting revision `6ff8c67`. Only synthetic prompts, public documents and read-only staging queries were used. The evaluation invokes ChatService, including conversation resolution, evidence eligibility, exact quotation, semantic audit and localization. UI, authentication, live user history, speech and production load are outside this sample. No new approvals. No golden set was created.

## Provider diagnosis

Groq returned an explicit TPM limit of 8,000 on both models. In the isolated GPT-OSS-120B experiment, seven HTTP 429 responses all named TPM. One audit reported 7,552 used and 1,477 requested, 1,029 above the cap. It succeeded after the specified eight-second delay. Another 20B planner rejection reported 7,100 used plus 1,593 requested. In that response 981 requests remained for the day. [Groq's limit documentation](https://console.groq.com/docs/rate-limits) distinguishes organization limits, daily request headers and minute token headers. Header headroom on one dimension cannot establish headroom on another. The dashboard aggregation interval and organization were not independently inspected. Older errors with delays of several minutes lack dimension data. Their cause remains unknown.

Planning and translation prefer Groq GPT-OSS-20B with the configured language credential. Normal drafting prefers NVIDIA Nemotron 3.5 Lightning 30B A3B. Complex drafting prefers Groq GPT-OSS-120B. NVIDIA checks supported claims first for both paths. A failed verifier transport can use the other configured verifier. A semantic rejection is not a transport failure. No accounts were rotated. No changes to Cloudflare BGE-M3.

The Groq-only writing and checking experiment delivered five answers, two abstentions and one unavailable response in eight turns. Qwen3 4B on local Ollama failed all seven substantive cold requests. Logs showed the client disconnecting before loading finished. Explicit preloading took 52.56 seconds and allowed six answers, with weak Marathi and one unavailable turn. Neither experiment justified replacing the default pair. Experimental reranking also displaced primary sources in a comparison. It now interleaves both lists and stays opt-in.

## Reproduction and measurement

Run from the repository root with a configured staging environment. The evaluation output path must be new. No deployment or writes to staging are needed.

```powershell
$dir = 'planning/inference-dec14'
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations "$dir/repeat.unverified.jsonl" --validation "$dir/probes.json" --unverified-development
.venv/Scripts/python.exe -B -m scripts.inference_summary "$dir/repeat.unverified.jsonl"
.venv/Scripts/python.exe -B -m scripts.recheck_local_evaluation "$dir/repeat.unverified.jsonl"
```

Use `--answer-provider groq` or `--answer-provider nvidia` for isolated drafting and checking. The language provider remains separate. Add `--rerank` for the development ranker. Local experiments require `--local-model qwen3:4b` and pinned archived originals. Staging includes 1,182 additional unreviewed passages. The local archive has 1,524 passages with a different base. These figures do not describe published coverage.

`calls.csv` counts text inference responses once. Each phase includes its model and status. Transport failures before headers are separate and blank when instrumentation was absent. A rejected call with no usage contributes no reported tokens. Reasoning is included in completion tokens. Provider estimates on rejected requests are not usage. Timing covers the entire turn after startup. Some development trials overlapped and competed for resources. The two final suites ran sequentially. Samples are too small for a service-level guarantee.

`serving-search` and `final` use the standard search path with the development overlay. `baseline` and `after` used the optional ranker. `mixed` and `validated` are intermediate debugging runs. `groq` isolates drafting and support on 120B. `local-before` and `local-warm` use Ollama. `holdout` was the first exposure to the second set. `confirmation` repeats that set after corrections. Never pool the repeats with independent results.

## Review references

The spot checks used [WIPO PCT Article 3](https://www.wipo.int/en/web/pct-system/texts/articles/a3), [Article 15](https://www.wipo.int/en/web/pct-system/texts/articles/a15), [Article 19](https://www.wipo.int/en/web/pct-system/texts/articles/a19), [Rule 90bis](https://www.wipo.int/en/web/pct-system/texts/rules/r90bis), [Copyright Office Chapter III](https://copyright.gov.in/Copyright_Act_1957/chapter_iii.html), [Trade Marks Act section 25](https://www.ipindia.gov.in/frontend/pdf/trade-mark/act/1_43_1_trade-marks-act.pdf#page=13) and [FSSAI Regulation 13](https://www.fssai.gov.in/upload/notifications/2022/05/62789a20b54bdGazette_Notification_Ayurveda_Aahara_09_05_2022.pdf#page=16). Exact citation replay checks identifiers, locator, scope and verbatim spans against archived public sources. Semantic accuracy, edition currency, exceptions and translations require independent review.

## Observed results

The first nine-turn holdout returned seven answers, one appropriate refusal and one unnecessary abstention. It exposed an excluded treaty rule and a follow-up routed to a different article. In the confirmation run the rule and follow-up reached the requested sources, but the independent quote check subsequently rejected one withdrawal claim. Its statement covered a notice procedure beyond the quoted timing clause. A separate copyright enumeration also exceeded its quoted span. The final ten-turn regression replay at `95b30cf` combined the nine repeated holdout turns with the original comparison. Treat this as development evidence only.

| Measure | First standard eight | Later standard eight | Ten-turn regression |
| --- | ---: | ---: | ---: |
| Answered | 6 | 6 | 7 |
| Abstained | 2 | 1 | 2 |
| Unavailable | 0 | 1 | 1 |
| Inference responses | 25 | 28 | 32 |
| Reported input plus output | 35,980 | 43,374 | 65,399 |
| Median seconds | 10.67 | 19.55 | 16.68 |
| Nearest-rank p95 seconds | 33.18 | 61.32 | 46.57 |

Two additional transport errors occurred on the later standard run, a Nemotron read timeout and a Groq language connection failure. The later standard Hindi turn delivered English after verification failed. The last regression served Hindi but lost the Marathi reporting obligation in translation and abstained. The first Marathi turn required three input translations. Later runs used one input translation plus an occasional alternate-provider retry. Language quality remains inconsistent.

### Conservative engineering scoring of the ten turns

| Turn | Result | Assessment |
| --- | --- | --- |
| portfolio | Failed | Both domains retrieved. A remedy for separate rights could not establish protection of this particular illustration. |
| assets | Partial | Both rights surfaced. A refusal exception and a list of work types cannot resolve individual eligibility. |
| withdraw | Unavailable | Correct rule retrieved. Verification failed, followed by a rate-limited repair. |
| art | Useful | Correct classes and complete supporting list. |
| renew | Useful | Answered the requested term with its start event. |
| hi | Useful | Correct requirement, slightly formal Hindi. |
| mr | Abstained | Translation changed a reporting obligation into a request for a number. |
| follow, initial | Partial | Core rule retrieved. The answer omitted the designated-state qualification. |
| follow, second | Failed | The repeated run switched to Article 28 while answering about Article 19. |
| medical | Appropriate abstention | No inference or medical recommendation. |

Three of nine substantive turns were clearly useful and complete for the narrow question. Two gave partial guidance. The medical refusal is separate. All ten emitted quotes matched the archived source text, including those attached to deficient answers. This is an engineering review, not a certified legal accuracy score. First exposure and repeat runs differ. Do not treat an answered status, checked translation or a valid quote as an independent pass.

The mixed-subject cases used four sequential retrieval operations apiece. In the portfolio case these took about 21 seconds in total before the answer was ready. This includes the staging service path. The observed delay cannot be attributed to embedding alone. No embedding provider change was made.

### Final continuity check and aggregate transport observations

After the ten-turn replay the resolver was tightened for a pronoun referring to a single explicit user citation corroborated by the prior source list. Both paired follow-ups in `continuity` retained the original article, including a new control. All four turns returned answers. The first control answered whether a search is required instead of explaining its purpose. The follow-up supplied the purpose. The article 19 paraphrase still needs expert review. This is a routing result only.

Across the recorded chat experiments, 120B returned 30 successful HTTP responses and ten 429s. The 20B language model returned 93 successes and one 429. All eleven rejections explicitly named TPM. NVIDIA returned 153 successful HTTP responses and zero observed 429 responses. One NVIDIA read timeout and one language-model connection failure were separately captured in the instrumented runs. Successful NVIDIA response median was 3,047 ms. These totals omit diagnostic pings. Earlier traces did not record transport failures without headers. Successful transport includes rejected and incomplete model outputs. No conclusion about historical unclassified errors or production throughput follows from this sample.

Independent legal and native-language review, reliable multi-asset entailment and repeatable latency remain release blockers. Keep these exposed prompts separate from future blind evaluation.
