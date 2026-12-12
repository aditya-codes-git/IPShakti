# Reviewed evidence operations

This branch contains a staging rehearsal. No migration, credentials, environment switch, hosted job or review decision was installed persistently. Follow the [review protocol](../sih26045-m1/review-intake.md) before considering real material.

## Collection and change control

1. Run scripts/collect_review_sources.py with --catalog deployment/review-sources.json and a new output path. Repeat for review-alternates.json, review-records.json and review-pages.json. Use the repository virtual environment with pypdf and beautifulsoup4. Output is exclusive. A failed capture or missing term returns a nonzero exit after recording the batch. The collector checks host, redirects, maximum size, expected PDF magic, optional input digest and archived SHA-256. It extracts page leads for review. A file can match every term and still be a draft. Review the title page, operative text and amendment chain.
2. The private local archive under data/processed/review-snapshots is excluded from Git. Access rights and durable custody remain open. Keep only permitted originals. Never commit signed links or original files. Reproduce the historical queue with scripts/report_review_coverage.py against the saved reports and matching local archive. A new checkout needs permitted originals. A new fetch may differ. Keep each capture separate and compare two archived hashes using scripts/diff_review_sources.py OLD NEW. This is a page text comparison. Scans, tables, graphics, dates and changes to legal effect need visual and independent review.
3. Run scripts/watch_knowledge.py --limit 20 --discover --alert --output <new-path> for full review. The scheduled variant checks daily sources plus weekly sources on Monday UTC. Four index pages supply candidate PDF URLs. An unfamiliar link can be an older publication. An empty index needs inspection. The hosted workflow uploads its report even on failure. A separate workflow checks for a scheduled artifact within 24 hours. Both depend on Actions availability. Configure independent operational oversight before relying on these alerts.
4. The listed role owner must triage critical changes within one working day. Record acquisition hashes, substantive comparison, affected locators, rights, dates, open dependencies and reviewer decisions. Missing observations expire automatically in reviewed mode. The public report job has no database access. A separate trusted staging runner must refresh sealed snapshots with scripts/observe_reviewed.py DIGEST --record before each deadline. Without --record it only lists snapshots. Check more frequently than the deadline to allow for network delays. A changed hash blocks the entire selected package until replacement or a documented resolution after an exact match. A failed fetch also blocks until a successful check. A new publication at a different URL requires manual impact review and quarantine.

## Review and rehearsal

1. Use isolated staging with the existing schema and knowledge migrations including knowledge_publication.sql. The sources topic constraint in database/schema.sql includes the additional national and international topics. Apply that constraint on an existing installation before indexing them. The companion database/reviewed_release.sql defines the projections, immutable manifests, audit observations and channel selection. Applying it creates no selection. The opt-in integration test executes the companion migration under rollback. It does not migrate a running deployment.
2. The original registry handles snapshot checks, per-version legal approval, table decisions, dates and activation. Use the existing reviewed index builder scripts/publish_knowledge_release.py only on approved versions under a separate unselected release. Never feed the candidate queue to it. Verify the evidence is the authoritative edition, all amendments and exceptions are accounted for, and all table cells, headings and footnotes have been reviewed. The system trusts the supplied rights and decision references. Independent review must establish their validity.
3. Set KNOWLEDGE_ENABLED=true and an explicit KNOWLEDGE_CHANNEL on isolated staging to opt into strict retrieval. No selection returns no evidence. Empty channel retains the previous snapshot mode. The existing authenticated legal reviewer endpoints gain POST /api/knowledge/packages/seal and /packages/select under that prefix. Use backend/review_routes.py for payload types. A different allowlisted reviewer seals the package. Per-version attestations identify the preparer, rights, decision, authority role, cadence and mandatory target IDs. The preparer is declared and must be checked against the intake record. Links use exact zero-based character offsets with exclusive ends and half-open legal intervals. Include all reviewed registry references. Resolve unreviewed links in the registry before sealing.
4. Observe the sealed digest, then submit digest and expected prior digest (null on first selection). The transactional switch requires a matching current package and checks live evidence. Restoring an earlier digest uses the same check. For a false alarm, obtain an unchanged observation within one hour and submit notes to POST /api/knowledge/snapshots/{id}/resolve. A changed document needs a new edition and review. A reviewer cannot clear a mismatching hash. The selector does not grant permission to publish externally.
5. Review manifests and links are queryable through the private DB. Runtime predicates use binding parameters. There is one channel per service configuration. A failure suspends the package, including historical queries, even if only one member is affected. Split independent topics operationally before broader use. The gate checks dependency coverage, but does not perform answer-time graph traversal. Measure fingerprint recomputation and provider costs with representative reviewed data before rollout.

## Reproduction

Run from the repository root in PowerShell. The database suite requires the existing isolated staging profile. Use fresh report names.

```powershell
$env:IPShakti_TEST_DATABASE='0'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider
npm --prefix frontend run test:voice
npm --prefix frontend run test:questions
.venv/Scripts/python.exe -B scripts/report_review_coverage.py
$env:IPShakti_TEST_DATABASE='1'
$env:IPShakti_TEST_ENV_FILE='.env.staging'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_release_postgres.py
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py lexical tmp/fresh-lexical.json
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py hybrid tmp/fresh-hybrid.json
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py live tmp/fresh-live.json
```

Use the unchanged Milestone 1 staging profile for those last three commands. Hybrid and live consume provider quota. The strict package simulation uses synthetic content and synthetic vectors, with no model request. The staging harness measures the existing 436-passage profile separately.
