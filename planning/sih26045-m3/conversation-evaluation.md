# Conversational routing and evidence audit

Full conversational coverage remains open. The five active subject groups are patents, PCT, biodiversity, food and AYUSH. Eighteen more domains have routing and reference links. The [Milestone 2 release blockers](../sih26045-m2/README.md) still apply. Candidate documents cannot support an answer until they are eligible. New topics in an approved review channel use the same search, quote checks and manifest recheck. This was tested with fixtures. No additional real source package was activated.

## Live results

The [runner](../../scripts/evaluate_conversations.py) uses real configured providers and a read-only staging repository. It stores synthetic multi-turn conversations in memory. No user accounts, browser or persistent conversation writes are involved. The prompts were authored for this audit. There is no independent expert answer key. JSONL files include raw, sometimes incorrect model output for diagnosis. They must never serve as legal authority or training labels.

The original set contains 16 conversations with 33 turns. The [baseline](conversation-before.jsonl) was frozen at e152443. The [matched run](conversation-matched.jsonl) used d664cb4 with three workers like the baseline. Provider availability and quotas varied. Counts measure returned statuses. They do not measure successful legal outcomes.

| Measure | Baseline | Matched |
|---|---:|---:|
| Answered | 7 | 5 |
| Asked for clarification | 17 | 1 |
| Abstained | 2 | 23 |
| Unavailable | 7 | 4 |
| Median seconds per turn | 2.09 | 2.42 |
| Passed structural citation and scope checks | 33 | 33 |

Twenty matched abstentions covered ten conversations about authorities outside the active collection. The remaining three were the two patent turns and a recipe follow-up. Both Hindi turns were unavailable. Other outages affected PCT and biodiversity follow-ups. Neither the decline in clarification nor a valid citation packet proves legal correctness. A trademark question previously elicited an unrelated medicine answer with real citations.

Intermediate runs are retained in chronological order as [trial](conversation-trial.jsonl), [recheck](conversation-recheck.jsonl), [after](conversation-after.jsonl), [final](conversation-final.jsonl) and [release](conversation-release.jsonl). These names describe development runs. Use the matched report for comparison. Early failures included copying a prompt example into another subject, selecting a recipe solely by ingredient overlap, omitting the second half of a comparison, and conflating source conditions. The changes removed the illustrative legal answers from planning, preserved explicit user references, filtered unrelated recipe rows, and added checks for missing legal concepts. The latter checks are conservative and incomplete. Product navigation still has fixed questions and shortcuts for common replies. Short product explanations use checked generation or original excerpts from pinned passages. Other legal queries use the existing issue planner. A model can still misread a product's use, pick the wrong topic, or omit a qualification.

The [separate set](conversation-unseen.jsonl) had 12 turns in six new conversations. Eight abstained, three answered and one was unavailable. At least one answer cited unrelated PCT material for a deposit question. Do not interpret the three answers as successes. [Validation](conversation-validation.jsonl) and [later retests](conversation-postfix.jsonl) are development checks after inspecting those failures. Both deposit turns eventually routed to Budapest and abstained. A label question returned Regulation 13 and its follow-up was unavailable. These runs do not constitute an untouched holdout.

The last change at 7dfcdcf checks user wording separately from planner-added terms. The [targeted patent repeat](conversation-patent-repeat.jsonl) returned Section 3(e) for the first turn. The follow-up was unavailable. Do not replace the matched counts with this retry. Offline tests passed 860 with 36 skips. The staging-enabled subset passed 83, including synthetic rollback and source-eligibility checks. No independent legal or native-language review was performed.

Run from the repository root with staging configured. Each report needs a fresh filename. The default serial run reduces simultaneous provider calls.

```powershell
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations planning/sih26045-m3/new-run.jsonl --workers 3
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations planning/sih26045-m3/new-unseen.jsonl --unseen
```
