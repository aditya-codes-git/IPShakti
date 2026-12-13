# Answer quality and isolated corpus trials

**Hold release.** No production deployment, writes to the knowledge registry, reviewer impersonation, activation or manifest selection. The previous staging inventory is 436 eligible passages in five domains. This work does not assert a new production count. The public API has no option to load the experimental index.

## Running the experiment

Use a private staging checkout with .env.staging, pinned public originals and synthetic prompts. Create a JSON array of conversations following [fresh.json](fresh.json). Each inner array holds a name, jurisdiction, initial question and optional follow-ups. Run from the repository root. Supply a new filename each time.

```powershell
$cases = 'planning/sih26045-answer-quality/fresh.json'
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations trial.unverified.jsonl --validation $cases --unverified-development --local-model qwen3:4b
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations hosted.unverified.jsonl --validation $cases --unverified-development
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations control.jsonl --validation $cases
.venv/Scripts/python.exe -B planning/sih26045-answer-quality/metrics.py
```

The first command uses an installed Ollama model and archived files. It rebuilds the intake, checks the manifest and uses in-memory SQLite FTS5 with English stemming over 1,182 non-table candidates plus 342 bundled base passages. It has no live eligibility or revocation feed and omits the 94 recipe entries. All evidence in that run is unverified. Keep the traces outside any publication process.

The second command consults staging via explicit read-only transactions and sends selected public excerpts to the configured generation providers. It merges the same 1,182 candidate passages with serving retrieval and rechecks version state on use. Pending material has lexical ranking only. The serving side retains its normal hybrid retrieval. No dated query can use experiment-only passages. Table flags exclude 11 versions. The third command tests the actual serving evidence boundary with a staging service instance. These are service probes, without browser, HTTP, login or persistence.

## Changes

- Reconcile the current user message separately from earlier context and retrieval hints. Search the original question alongside open issue expansions, with deduplication and existing issue, jurisdiction, locator and evidence-budget checks. Preserve exact provision requests. Search adds latency and can still rank irrelevant material.
- The verifier requests a reason, source support, relevance and scope for each claim. Uncited passages may veto through conflicts but cannot supply support. Checked legacy index partitions remain supported. A single model can still make correlated errors in drafting and review. A synthetic duty/optional contradiction passed NVIDIA's old review and failed Groq's new review. NVIDIA returned 429 on retest, so this is not a controlled same-model improvement.
- Separate guardrails check post-grant rights versus acquisition criteria, sibling references, numbered paragraphs, misplaced exceptions and mandatory acts paraphrased as discretionary. These conservative text checks can reject valid paraphrases. They do not prove general entailment.
- Translation now uses keyed fields, restores protected references and checks numbers, language, statutory pinpoints and meaning. Fixed partial-answer notices enter the fidelity check. The local experiment uses a longer per-call timeout for translation within its overall budget. English fallback remains when translation fails.
- Correction to the previous report — 150 is the per-publication indexing cap. The reviewed manifest records a release per member. The new --reviewed-ids option accepts a JSON array of independently reviewed IDs and produces deterministic, resumable batches. Every batch goes through the existing publisher. A failure can leave earlier batches indexed but unselected. Resume with exactly the same input. Never select partial batches as a serving snapshot. A 321-ID simulation yielded 150, 150 and 21. Actual cross-batch sealing, source observations, revocation and channel selection require independent reviewers and a staging integration test. No live publication attempted.

## Measurements

[Criteria](criteria.md) and 17 new turns were committed before edits. The new set became diagnostic data after its first run. Later runs are repeats. Raw traces include known wrong answers. Do not treat them as legal guidance, training labels or gold answers.

| Service run | Answer | Abstain | Clarify | Unavailable | Median / p95 seconds |
|---|---:|---:|---:|---:|---:|
| [Prior post-review control](../sih26045-approval-audit/post.jsonl), 30 turns | 6 | 17 | 1 | 6 | 2.82 / 29.00 |
| [Paired repeat](repeat.jsonl), 30 turns | 4 | 14 | 1 | 11 | 6.82 / 90.39 |
| [Fresh serving](new.jsonl), 17 turns | 2 | 8 | 1 | 6 | 10.04 / 90.71 |
| [Fresh expanded](new.unverified.jsonl), 17 turns | 3 | 0 | 1 | 13 | 24.36 / 60.04 |
| [Local expanded](local.unverified.jsonl), 17 turns | 14 | 3 | 0 | 0 | 24.32 / 47.93 |

The paired repeat and fresh rows use one worker. The prior control used two. The first two-worker iterations are paired.jsonl and final.jsonl on the 30 prompts, serving.jsonl on the 17, and fresh.unverified.jsonl and final.unverified.jsonl on the expanded set. Despite their filenames, final* are intermediate iterations. All runs are retained. Hosted quota failures, database disconnects, DNS errors and timeouts confound comparison. The single-worker runs preceded final validation and translation corrections. No improvement in live accuracy or latency has been demonstrated.

### Human-readable scoring

I inspected the replies separately from automated acceptance. A complete pass requires the right subject, operative rule and qualifications, direct resolution of each requested point and requested language. This is an engineering assessment, without independent legal or native-speaker certification.

- Paired repeat — 0/30 clear complete passes versus 1/30 previously. Two general food answers missed nut-specific disclosure or the precise warning question. Hindi and Marathi fell back to English. One used a different patent exclusion, the other included an unrelated treatment rule. The supplement question now reached the nutraceutical gap instead of receiving an Ayurveda Aahara answer. This is one routing improvement. The English cultivation and machine questions were unavailable. No inference of corrected live advice is warranted.
- Fresh serving — 0/17 clear complete passes. The new-use answer transferred a condition between branches of [section 3(d)](https://www.ipindia.gov.in/acts/patent-act-1970/section-3). The PCT reply did not distinguish inventor from applicant or resolve withdrawal authority under [Rule 90bis](https://www.wipo.int/en/web/pct-system/texts/rules/r90bis).
- Hosted expanded — 0/17 clear complete passes. One turn cited new design and copyright passages. It found the duration but changed the Controller's duty in [section 11](https://www.ipindia.gov.in/acts/designs-act-2000/section-11-4) to discretion. Food replies blurred the location of the designation and logo under [regulation 13](https://www.fssai.gov.in/upload/notifications/2022/05/62789a20b54bdGazette_Notification_Ayurveda_Aahara_09_05_2022.pdf#page=17). The follow-up missed the intended consumer group.
- Local expanded — increased answer volume cannot justify release. The local generator and reviewer used the same small model. Examples include assumed automatic protection for a box, wrong subject for research transfers, repeated packaging advice after a follow-up, actor substitution on PCT withdrawal and missing qualifications under [Nagoya Article 12](https://www.cbd.int/abs/text/articles?sec=abs-12). No trustworthy aggregate legal accuracy estimate is available.
- Structural checks passed on all recorded packets, including 9, 4, 8 and 34 claim/quote associations respectively in the last four rows. No experimental citation appeared in serving runs. A real quote can support the wrong assertion. The final deterministic checks rejected the original unsupported eligibility assertion on replay, neither flagged nor changed the 15 claims in the prior post control, and flagged the later new-use and design errors. Replay does not establish a correct replacement answer.

### Language retest and remaining gates

The three parallel prompts in language.json are a subset of fresh.json. The local iterations were language, localized, budget and checked, each ending in .unverified.jsonl. Initial translation timeouts were followed by a longer local translation allowance. In budget, two outputs rendered the word partial as complete. The [last run](checked.unverified.jsonl) kept the partial notice and Schedule E intact for both Hindi and Marathi. Their wording still distorted the rule and Hinglish fell back to English. Score 0/3 acceptable translations. The automated checks are inadequate for legal translation. Do not use Qwen 3 4B as a serving fallback.

No changes to frozen tests. 891 passed, 37 skipped in the last Python suite. Environment-dependent tests including live rollback-only integration remain unverified. Before release, fix provider capacity and connection reliability, rerun under matched conditions, and use independent native-language and legal reviewers for substantive judgments. All 1,193 intake versions still need legal review. The prior unresolved links, table dependencies, edition and rights checks, and missing legacy originals remain blockers. No metric here certifies current legal accuracy.
