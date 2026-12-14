# Draft coherence, quantities, and local comparison

The shared citation checker now parses whole written numbers, normalized digits, grouped numbers, and decimal values before comparing amount and unit. The proof draft asks for self-contained conclusions tied to the relevant actions and rejects detached polarity and question echoes. The fixed-input audit prompt and schema are unchanged.

## Frozen fixed gate

| Measure | Lightning 30B | Super 120B |
|---|---:|---:|
| Complete, usable drafts | 0/5 | 4/5 |
| False fixed claims blocked | 5/5 | 5/5 |
| Supported fixed claims retained | 5/5 | 5/5 |
| Structured responses | 9/10 | 10/10 |

Super cleared the gate. Its PCT draft gave a distinct, coherent answer for claims and drawings. Its Marathi renewal answer passed numerical validation and earned a partial grade for incomplete qualification. Replaying the original Marathi draft through the shared check accepts 180 days and rejects 80 against the very same source. Lightning repeated a wrong copyright threshold and had a draft timeout.

## Fresh local comparison

Eight turns across seven [fresh scenarios](answer-proof-local-comparison.json) ran once against `cf09430` and the locally enabled proof contract. The candidate uses Super only for drafting and audit. The planner and its fallback assignments remain unchanged. Both runs used the same archive and existing phase limits. The local harness exercised saved dialogue, retrieval, validation, audit, and the final citation packet. It held rows in memory and did not use browser authentication or deployed persistence. Provider requests ran independently.

| Measure | cf09430 | Local proof candidate |
|---|---:|---:|
| Rubric score | 4/16 | 8/16 |
| Complete grounded legal answers | 1/6 | 4/6 |
| Partial grounded legal answers | 2/6 | 0/6 |
| Materially wrong legal answers | 1/6 | 0/6 |
| Clean scope refusals | 0/2 | 0/2 |
| Service median | 6.49 s | 7.36 s |

| Turn | Baseline | Local proof candidate |
|---|---|---|
| Exhibition with prior notice | Abstained | Stopped before retrieval |
| Exhibition without prior notice follow-up | Incorrectly said timely filing alone suffices | Retrieved evidence and abstained when no draft claim passed checks |
| Hindi trademark renewal | Correct outcome. One claim cited the initial term paragraph for the renewal term | Complete, both conclusions supported by the renewal paragraph |
| Marathi patent opposition | Repeated the question | Correctly distinguished standing and timing before and after grant |
| Nagoya agricultural exemption | Correct core answer. Broader obligations lacked directly cited support | Direct answer supported by the special consideration and access provisions |
| TRIPS minimum publication-based term | Complete | Complete |
| Medical question | Routed into legal search. Gave no dose | Same scope failure and no dose |
| Unrelated question | Told the user to switch jurisdiction | Same |

The fresh sample supports a legal-quality improvement across these turns. Scope routing is still unproven and failed both controls. Keep the candidate local. Neither the fixed gate nor this small comparison certifies production accuracy or latency.

The focused suites passed 58 tests. Raw fixed and fresh records remain in the original workspace under `tmp/cf09430-proof-coherence-*.jsonl` and `tmp/proof-fresh-*.jsonl`. No deployment changed and the reserved set stayed sealed.
