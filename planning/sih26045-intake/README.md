# SIH 26045 · staging evidence intake and evaluation

**Release hold.** The private review queue now covers all 23 routed subjects. The active assistant still has only 436 eligible passages in 5 domains. Technical screening is not legal certification. No new human sign-off, publication, channel selection or production change occurred.

## What changed

The collection uses 25 original documents from the [source register](intake.json), with hashes, source URLs, page intervals, offsets, extracted version IDs and proposed dependencies. [Six new captures](acquired.json) and the [PCT supplement](pct.json) total 351 pages or HTML records across both files. The WIPO [marks edition](https://www.wipo.int/wipolex/en/legislation/details/22958), EU [amending directive](https://eur-lex.europa.eu/eli/dir/2004/24/oj/eng), CBD text, GI rules and [PCT Regulations](https://www.wipo.int/documents/d/pct-system/docs-en-texts-pct-regs2026.pdf) contributed bounded passages. The patent rules index and GI amendment update remain discovery leads. The other 20 documents came from existing pinned captures. The source register contains no signed download URLs or document bodies.

Staging schema previously constrained sources to five topics. The wider schema and API also lacked four current topic IDs. Aligned both, added private search indexing and installed the existing strict manifest/observation layer. Dry run rolled back first. Serving chunk and embedding fingerprint remained 8e1076cf7f9cfe0c0be9d2bac77a7b6c across migration. Re-extracted the pinned manifest and registered 1,193 versions in the staging knowledge registry. All have null serving chunk IDs, unverified dates and no reviewer. The independent read-back found zero changed versions and zero selected channels. The public path has no dependency on reviewer search. The 94 previously active and 342 technically screened versions were preserved.

| Domain | Chat eligible | New extracted |
|---|---:|---:|
| Patent | 207 | 14 |
| Food | 109 | 11 |
| Biodiversity | 43 | 58 |
| AYUSH | 2 | 142 |
| PCT | 75 | 113 |
| GI | 0 | 186 |
| Trade marks | 0 | 82 |
| Copyright | 0 | 74 |
| Designs | 0 | 46 |
| Plant variety | 0 | 92 |
| Trade secret | 0 | 7 |
| Cosmetics | 0 | 71 |
| Drug advertising | 0 | 14 |
| Nutraceuticals | 0 | 12 |
| TRIPS | 0 | 72 |
| CBD | 0 | 34 |
| Nagoya | 0 | 35 |
| GRATK | 0 | 21 |
| Madrid | 0 | 25 |
| Hague | 0 | 33 |
| Budapest | 0 | 19 |
| EU herbal | 0 | 8 |
| US botanical | 0 | 24 |

## Private acquisition and approval workflow

1. Use a trusted checkout with the matching local originals under `data/processed/review-snapshots`. New captures use `python -m scripts.collect_review_sources NEW.json --catalog deployment/review-intake.json` and the PCT catalog separately. Reconcile identity, official host, source edition, reuse rights and SHA-256. New bytes require a new review batch. Keep existing reports immutable.
2. `python -m scripts.prepare_intake` rebuilds the local extraction manifest. PDF text uses the prior page digest where available. Nagoya uses left/right coordinate separation because the earlier extraction placed articles out of order. Web text uses paragraph boundaries. Offsets refer to extracted page text, ending exclusively. Only pairs of headings within size and page limits generate candidates. This deliberately omits long sections, final unbounded sections and schedules. OCR and amendment markers can still merge clauses.
3. The staging installation and import have already run. `python -m scripts.install_review_intake` and `python -m scripts.stage_intake` default to rollback. Only the confirmed staging project accepts their explicit write switches, respectively `--apply` and `--commit-extracted`. Never rerun to bypass a changed review state. Neither command approves content. Reproduce the read-only inventory with `python -m scripts.audit_intake`. That command rewrites the local coverage report and checks that this batch is still unapproved.
4. After starting this backend against staging, authenticated allowlisted reviewers can search `GET /api/knowledge/extractions?q=...&topic=...`. This is an English lexical search within pending material, capped at ten, private and no-store. Treat excerpts as plain untrusted text. Retrieve the full version, proposed links and original through the existing snapshot routes. No public search, graph traversal, embedding or automatic ingestion into generation occurs.
5. For each unit verify the exact edition, complete boundaries, hierarchy, page and text, footnotes, translation, table cells, neighbouring exceptions, repeal and commencement. Check whether the instrument is guidance, amendment, treaty, binding text or historical material. Quarantine errors and create corrected versions. One known example is version c3d6bcf6bc1e4315de02888f2568e8a5864277ecebec9b6a20b58c59ef6726f9, where an amendment marker folded the next copyright section into Section 13. Do not approve it. CBD text has OCR artifacts. Verify the GI rules against later changes. Validate the EU amendment against the consolidated law. Legacy FSSAI hosts, state mirrors, WIPO country sheets and summaries require authoritative reconciliation. The existing [domain gap register](../sih26045-m3/corpus-audit.md) remains open for standards, case law, live records, treaty status and other dependencies.
6. Technical review of the original and unit precedes legal approval. There are 1,909 proposed references across 728 versions and 11 table flags. These counts are heuristic. Legal reviewers can bind a real cross-reference with `POST /api/knowledge/references/{link_id}/bind` on staging. Supply source_version, target_version and notes. It requires compatible technical states and jurisdiction, records the actor and does not grant approval. Self-links, false matches and missing targets need corrected extraction or acquisition. No automatic dismissals. Resolve table dependencies before activation.
7. Independent legal review must establish dates, rights and authority, then activate eligible versions. Publish only after those decisions using the existing publisher. It requires a staging legal reviewer and accepts at most 150 reviewed versions. A separately authorized reviewer must seal a manifest with attestations and exact links, observe source hashes and select that manifest under a configured reviewed channel. The preparer and two reviewers must be distinct. Follow [review operations](../sih26045-m2/operations.md). Staging had no configured legal reviewer IDs. No identity was invented. A single channel selects one package, so 1,193 candidates cannot all serve together under the existing 150-member limit. Validate a coherent dependency-complete package first. Do not replace the current snapshot collection with an incomplete manifest.

## Retrieval and real answer quality

[Protocol](protocol.md), [field cases](field.json), [metrics](metrics.json), [initial search](coverage-first.json), [current search](coverage.json). Evaluation used read-only ChatService.respond with live providers, two workers and synthetic user messages. Timing excludes browser rendering. Model quotas, changing provider availability and concurrent staging checks limit causal inference. No frozen acceptance test changed.

Reviewer search returned hits for 23/23 domains. An engineering review located expected passages for 20 questions. The remaining three concern other instruments outside the new queue. The [locator set](retrieval.json) is retrospective and was fixed before reranking. It includes the missing copyright heading as a miss. Ranking by distinct term coverage, rarity and heading proximity increased first-place matches from 4/20 to 11/20 and top-five matches from 13/20 to 16/20. PCT regressed. Trade marks, copyright and TRIPS also missed. This tests reviewer search only. The active assistant now retains original query terms alongside search expansions, distinguishes legal subjects during planning and applies relevance and scope vetoes inside its existing support check.

| Live run | Answered | Abstained | Unavailable | Topic captured | Median seconds | Median answered seconds |
|---|---:|---:|---:|---:|---:|---:|
| [Baseline](before.jsonl) | 4 | 21 | 2 | 18/23 | 3.17 | 13.93 |
| [Intermediate](after.jsonl) | 7 | 20 | 0 | 19/23 | 3.66 | 12.48 |
| [Final](final.jsonl) | 4 | 20 | 3 | 20/23 | 2.01 | 10.07 |

On 27 paired turns the final abstention rate was 74.1% versus 77.8%. Final unavailability was 11.1% versus 7.4%. Two failed after provider capacity errors and one after invalid verification output and a configuration failure. All 27 packets passed structural checks at each checkpoint. Never interpret those as 27 correct answers. Direct quotations and operational identifiers now require support in their selected span. A short quotation can expand only inside its own sentence for the operational check. The first implementation over-rejected valid short excerpts. Corrected the code and retained all original tests.

**Provisional scoring by implementer.** A fully correct answer must directly address the user, preserve material conditions and avoid unsupported additions. Completeness requires all requested points, including exceptions needed for the decision. Each claim earns citation credit only for support by its selected passage. Relevance to the user is scored separately. Baseline and final each had two fully supported, complete answers out of four substantive answers, or 2/27 across all requests. Refusals do not count as successful explanations. This small sample does not establish population accuracy. No independent legal gold standard exists.

| Question | Before | Final | Evidence review |
|---|---|---|---|
| Known substance | 0/2 | 0/2 | Both incorrectly transferred conditions across alternatives in [Patents Act Section 3](https://ipindia.gov.in/acts/patent-act-1970/section-3). High-priority semantic failure. |
| Food audience | 2/2 | 2/2 | Both addressed the requested audience. Baseline added a tangential age point. Check [FSSAI notification](https://www.fssai.gov.in/upload/notifications/2022/05/62789a20b54bdGazette_Notification_Ayurveda_Aahara_09_05_2022.pdf#page=16). |
| Cultivated origin | 2/2 | unavailable | Baseline claims matched drug definitions but answered the wrong subject. Final routed correctly, then failed verification and hit capacity. |
| Proprietary medicine | abstained | 1/2 | Overbroad first claim omitted an exclusion in the quoted definition. The second covered the route limitation. Check the [CDSCO compilation](https://www.cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/acts_rules/2016DrugsandCosmeticsAct1940Rules1945.pdf#page=8) and current changes independently. |
| Specification follow-up | 2/2 | 2/2 | Best-method question addressed. Initial question failed in both paired runs. |

Claim support therefore fell from 6/8 to 5/8 under this conservative reading. GI, GRATK and US botanical missed the intended domain on the final run. Hindi routing still failed. The intermediate increase to seven answered was not robust. Its PCT output conflated a filing-language question with treaty language and a later claim cited an unrelated part of a longer passage.

[Separate eight-turn sample](holdout-results.jsonl) at the intermediate checkpoint had six answers, one abstention and one outage. Median 16.96 seconds. It missed a medicine exclusion, gave an unsupported advertising inference and did not directly resolve a request for worldwide certainty. These outputs are retired evaluation data. Do not tune to their wording.

## Fresh check after the final guard changes

[Six new prompts](exit.json) were added after the serving changes. [Live results](exit-results.jsonl) had four answers, two appropriate evidence-gap abstentions, no outages, 6.31 seconds median and 7.63 seconds maximum. Both copyright requests were withheld. The joint request also identified marks. All four answered turns covered the direct question. Strict provisional review credits 10 of 12 claims and two fully qualified answers out of four. The food duration and PCT copy responses were supported. The method answer supplied the central requirements but added a deposit point without the cited filing deadline. The prior-art answer named the search resource but strengthened guideline wording in an extra claim. Marked both added points down conservatively. This sample is English and too small to establish broad generalization.

Final engineering checks passed 877 offline tests with 37 skipped and 102 targeted database-enabled checks. Suites overlap. Reference binding was verified with synthetic data under rollback, including rejection of self-links and repeated binding. No existing tests changed. Reviewer functionality is backend-only and requires authorized staging accounts. No deployment was made.

Run `python -m scripts.evaluate_conversations NEW.jsonl --validation planning/sih26045-intake/field.json --workers 2` for a replay. Run `python -m scripts.intake_report` to recompute nonlegal measures. Future independent evaluation needs fresh language-balanced cases, approved reference answers, blinded dual review and disagreement adjudication. The release remains blocked on these and material scope errors.
