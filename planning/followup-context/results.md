# Follow-up context correction

Base revision is `27e3466`. Models, corpus, retrieval ranking, three-call architecture and UI are unchanged.

## Confirmed causes

The shared saved-conversation adapter constructed history exclusively from user questions. The planner, draft and audit never saw previous assistant claims. A reference to something introduced in an answer therefore lacked its conversational referent.

The deterministic standalone-conclusion filter treated an introductory comma as a sentence boundary. A real local draft said “Yes, the protection period can be extended by five years.” Its citations passed, but the filter discarded it before semantic audit. The fully corrected run sent that sentence through the audit and published it with supporting spans.

The original production abstention has no exported phase outputs, so attributing that individual turn to one precise gate remains unproven. Both defects are directly established from code and local traces.

## Correction

Recent dialogue now includes bounded, ordered user questions and assistant claim text. All three phases receive it. Prompts explicitly restrict prior assistant claims to reference resolution, never legal authority or confirmed user facts. New-subject detection removes previous dialogue before drafting and auditing. Existing jurisdiction/date/label history boundaries remain intact.

Bare yes/no responses, separate polarity sentences and question echoes remain rejected. An introductory comma in a substantive sentence no longer prevents semantic audit. Citation, quantity, language, conflict and semantic proof checks remain required. There is no additional model call or repair loop.

## Local verification

100 targeted tests passed, including existing proof, saved context, staging isolation and production source eligibility tests. Added tests establish ordered bounded context, clearing on subject change, unchanged fact management and mandatory audit rejection for unsupported comma-opening claims. No existing assertions were removed or weakened.

Fresh patent-start-date, design-extension and copyright-assignment follow-ups returned answers in both the frozen baseline and corrected candidate, 3/3 each. There is no demonstrated aggregate uplift on these three questions. Candidate latencies were 4.53, 4.30 and 5.27 seconds, versus 6.08, 6.94 and 5.45 seconds for baseline follow-ups. This sample is too small for a latency guarantee.

Additional Hindi and Marathi follow-ups answered in 4.12 and 4.97 seconds. A false prior assistant statement asserting perpetual worldwide assignment was rejected with abstention in 5.27 seconds. Provider inputs and outputs were captured locally in `baseline.json`, `candidate.json` and `extra.json` beside this report. Run `scripts/check_followup_context.py` with the corresponding mode and output path to reproduce, using configured local provider credentials. These runs used the frozen 1,524-passage archive, not a copy of the complete production database. The golden set was not accessed.

## Remaining limitation

The copyright territorial-default answer was legally plausible, but its retained citation span contained an exception rather than the operative territorial rule. The semantic audit accepted the wrong span in both baseline and candidate. This is an existing citation-selection failure, not a verified improvement. These engineering results do not establish independent legal accuracy or universal follow-up reliability.

Unrelated pre-existing workspace changes were excluded from this release. Rollback target is `27e3466`.
