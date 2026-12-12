# Milestone 1 · source and reviewer preparation

[Inventory of 14 staging records and seven review candidates](source-inventory.json) · [Approved scope](../sih26045-audit/architecture.md)

**Status as of 12 December 2026** — unassigned, no legal sign-off, no publication. No external reviewer has been contacted. This is intake preparation for C. Nothing here changes eligibility.

## Evidence boundaries

The inventory records the isolated staging source_inventory query, joined by exact URL to deployment/knowledge-watch.json. Two PCT records share a URL. The Section 3 watch entry lacks a body hash. The recipe supplement lacks a matching watch URL. A watch hash describes the manifest and does not attest to the bytes currently served by an issuer.

The three candidate PDFs in the existing local category review packet matched its SHA-256 values. The inventory includes page leads and review instructions, without copying original text or promoting candidate excerpts. The other four records were selected from data/processed/phase1/corpus.json by patent topic and titles containing both “2024” and “rule”. Paired titles have distinct records. Check editions and language before deduplication. Their catalog hashes have not been independently validated. This list is the starting queue, not a completeness statement.

## Proposed review assignments

| Priority and subject | Required reviewer expertise | First decision and evidence to obtain |
|---|---|---|
|1. Indian patent and TK|Indian patent practitioner with AYUSH examination experience|Reconcile Section 3 excerpts to official consolidation and current amendments. Reconcile 2024 Rules candidates and any subsequent instruments. Mark binding text versus guidance. Verify TKDL access terms.|
|1. Regulatory classification|AYUSH regulatory practitioner and independent drugs-law specialist|Check historical definitions against current originals. Review CDSCO definition leads, First Schedule references, exclusions, route boundaries and material evidence requirements. Confirm permitted use of authoritative texts and standards.|
|1. Food|FSSAI subject expert|Compare definition order, regulations, schedules, recipe list, exclusions and labelling dependencies. Confirm current versions, tables, amendments and rights. Obtain missing nutraceutical scope.|
|1. ABS|Biodiversity practitioner familiar with community knowledge and resource access|Obtain Act and 2023 amendment lineage. Reconcile applicability dates, rules, replacement provisions, regulations and forms. Separate actor, use, transfer and exemption questions.|
|2. International|Treaty and filing specialist|Check PCT instrument identity, relevant versions and party status. Keep domestic and treaty evidence distinct. Other treaty and market packages remain outside this milestone.|
|Across queues|Hindi and Marathi native legal translators, independent adjudicator, privacy reviewer|Blind-review meaning, negation, script and legal terminology. Review redaction and rights. Resolve disagreements without editing the frozen development baseline.|

## Onboarding and review record

1. Sponsor verifies identity, expertise, conflicts, availability, confidentiality and any commercial interests privately. Record a pseudonymous reviewer ID and assignment scope. Keep identities and supporting documents outside Git. Separate preparer, domain reviewer and adjudicator roles.
2. Provide synthetic development scenarios and public or permitted originals only. Calibrate on matched and near-miss examples including a wrong instrument with the same locator. Never expose live user turns or provider secrets.
3. Two reviewers independently identify decisive facts, permitted outcomes, unacceptable conclusions, required authorities, supporting and limiting text, exact clause/page/table coordinates, legal date and uncertainty. Record negative cases and acceptable alternative pinpoints.
4. Adjudicate disagreements and log rationale. Leave conflicts unresolved until supported. Keep future holdout labels outside the development set. No promotion on technical screening alone.

Record template for the controlled review register follows. Empty fields prevent sign-off.

```json
{
  "assignment": null, "reviewer_id": null, "conflict_check": null,
  "instrument_id": null, "issuer": null, "authority_type": null,
  "jurisdiction": null, "language": null, "official_url": null, "sha256": null,
  "right_to_use": null, "locator": null, "page_or_cells": null,
  "effective_from": null, "effective_until": null, "interval_verified": false,
  "supersession": [], "dependencies": [], "exceptions": [],
  "scenario_id": null, "required_facts": [], "allowed_outcomes": [],
  "required_spans": [], "forbidden_assertions": [],
  "reviewed_at": null, "decision": "pending", "adjudication": null
}
```

## Evaluation data and incident boundary

| Flow | Exposed data | Responsible role and stop condition |
|---|---|---|
|Local deterministic tests and CI|Synthetic inputs and test outcomes only|Evaluation lead stops on unexpected network use, user data or secrets. Preserve failure before correction.|
|Staging retrieval|Synthetic query to embedding provider for hybrid runs, read-only official evidence from isolated database|Knowledge lead stops if release, environment or count differs. Reconcile changes before comparison.|
|Staging live|Synthetic questions, permitted passages and draft claims to configured inference providers|Platform lead stops on sustained throttling, provider change without review, unexpected data or scope mismatch. No fallback to production.|
|Database regression fixtures|Synthetic users and test records scoped to staging transactions|Database owner checks transaction rollback and isolation. Stop on persistent fixture writes or wrong target.|
|Actual customer use, outside these trials|Identity and history, product facts, language transformations, media and provider processing|Privacy lead must review processor terms, retention, consent or other basis, deletion and escalation before expanded testing. No customer material is approved by this exercise.|

Retain redacted counts, stage timings, provider status, prompt hashes, token usage where available and synthetic source IDs. No raw private prompts, credentials or provider responses in checked-in reports. A scope leak, unverified substantive answer or unexpected private data blocks release. Quarantine artifacts, notify the responsible role through the approved incident process and re-run after review. No production deployment is part of this milestone.
