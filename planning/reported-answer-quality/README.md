# Reported conversation regressions

Local-only engineering fixes for the three conversations reported on 12 December 2026. No sources were published, stored conversations rewritten, or changes pushed/deployed.

## Changes

- Resolve comparisons and simplification requests against owned conversation history, including polite requests and planner outages. Preserve both frameworks when comparing them.
- Explain recorded evidence gaps and unresolved requirements from saved assessments instead of rerunning retrieval. Preserve earlier unresolved recipe questions after a label-only follow-up.
- Plan evidence around the current request. Do not turn an absence of health claims into an unsolicited claim-clearance task.
- Match definitions to their actual eligible passages, including definition orders. Preserve issue mappings across quote typography normalization and group newly generated claims by issue.
- Filter recipe evidence by names actually present in source metadata and the request. Shared ingredients alone do not establish a recipe match.
- Reject unsupported blanket health-claim bans, universal Category A assertions, and conflated Schedule B requirements. An Act title alone is not a cosmetic-category assertion.
- Give plain-language requests an explicit, bounded generation contract. Any redraft still passes the normal source checks. Presentation failures are not reported as missing evidence.
- Preserve existing English read-aloud support for research-status responses.

## Verification

`python -m pytest -q`: 729 passed, 34 skipped. One existing Starlette/AnyIO deprecation warning. Frontend build and the 16 voice tests passed during this pass; the build retains its existing chunk-size warning.

`scripts/evaluate_reported_exchanges.py --run --record-drafts` uses real providers, the active staging source release, a read-only database connection, and synthetic owned history. See `live-all.json` for per-turn answers, timing, routing, checks and the backend code fingerprint. Optional captured drafts are explicitly **unverified**, not accepted answers. Earlier diagnostic reports retain failures and must not be treated as final successful runs.

The combined run passed cosmetic and food checks but failed plain-language presentation. After correcting conflicting generation instructions, `live-definition.json` passed all four definition/comparison/simplification turns. Both frameworks remain present in the simplified answer. These are focused runs, not a single all-green combined run. The last comparison took 36.49 seconds and simplification took 15.44 seconds; latency remains a limitation.

## Limits

- The active corpus still lacks eligible cosmetic category criteria for the reported foam question. The correct improvement is an honest explanation of that gap, not a fabricated classification or repeated intake.
- A research-status summary performs no new legal verification. A provisional intake hint is not category approval.
- No independent legal review or comprehensive regulatory accuracy measurement occurred. These examples and automated checks do not prove correctness for every product.
- Provider capacity, retries and source checks can increase latency or prevent an answer. Review per-turn timings rather than treating an eventual pass as a speed guarantee.
- Local backend health reports `checked_issues_v10`; the frontend remains available at http://127.0.0.1:5173 with the existing authentication gate.
