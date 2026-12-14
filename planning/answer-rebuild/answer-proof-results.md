# Fixed-input answer-and-proof comparison

**Decision. Hold the candidate before integration.** Neither model passed the [frozen gate](answer-proof-gate.md). The candidate remains an isolated module and is outside the application request path. No fresh end-to-end questions were run.

Both models read the same five archived evidence packets and independently audited the same ten fixed claims. Each request used the existing NVIDIA client and phase limits, without fallback. All responses parsed. Drafts were also checked against the current application citation and number guards.

| Measure | Lightning 30B | Super 120B |
|---|---:|---:|
| Complete, usable drafts | 0/5 | 3/5 |
| Audit rejected false fixed claims | 5/5 | 5/5 |
| Audit retained supported fixed claims | 5/5 | 5/5 |
| Structured responses completed | 10/10 | 10/10 |
| Median draft time | 3.47 s | 4.95 s |
| Median audit time | 1.31 s | 2.47 s |

The audit improved over the prior fixed-input comparison on the same cases. Lightning previously rejected three of five false claims and retained three of five supported claims. Super previously rejected five false claims and retained four supported claims. The new audit exposed whether the rule or its application failed. Super sometimes supplied a reference explaining a rejection despite instructions to leave it empty. The deterministic caller excluded those claims using the rule and application statuses.

| Draft case | Lightning | Super |
|---|---|---|
| Cosmetic retention, Marathi | Restated the question and selected a nonexistent span. | Correct core rule. The existing numeric check rejected the combined claim. It read the source's written-out 180 days as 80 days. |
| Copyright reproduction threshold | Contradicted itself at exactly 50 and at 51. | Correct and cited the operative threshold. |
| PCT claim and drawing amendment | Incorrectly allowed drawing amendments in the Article 19 filing. | Gave the correct separate procedure but opened the answer to the combined question with “Yes,” then said “No” in a separate claim. |
| Plant-variety biodiversity exception | Used the wrong subsection and selected an irrelevant span. | Correct and cited the applicable exception. |
| Trademark resale, Hindi | Mentioned ordinary resale only and cited the market-placement condition without the operative resale rule. | Covered unchanged resale and the changed-goods exception with relevant spans. |

The stronger audit is worth preserving as an isolated result. Five hand-selected packets and short mixed drafts do not establish general legal accuracy. The new draft contract still failed the frozen complete-answer threshold on both models. The Marathi example independently exposes a deterministic quantity-normalization problem. The PCT example shows a separate answer-coherence problem. No additional model phases were used or added.

The focused engineering suites passed 45 tests. Raw inputs and traces are in the original checkout's `tmp` directory under `cf09430-fixed-model-inputs.json`, `cf09430-proof-contract-frozen-run.json`, `cf09430-proof-contract-lightning.jsonl`, and `cf09430-proof-contract-super.jsonl`.
