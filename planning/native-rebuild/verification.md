# Native research rebuild verification

## Implemented

Private account-owned workspaces organize existing conversations, editable product profiles, server-snapshotted findings, evidence, unresolved outcomes and user-maintained actions. Reports export real research as Markdown or print-ready HTML. Existing chats, authentication, source management, answer checks, voice controls and attachments retain their integrations.

The rebuilt interface adds native-inspired navigation, Spotlight search, document-like answers, exact-substring source highlights, a resizable inspector, source-document search and filtering, and an original state-linked intelligence aperture. Existing React, TypeScript, Tailwind, Radix/shadcn, Framer Motion and lucide dependencies are reused. No dependencies were added. Dot loaders share one implementation under frontend/src/components/ui. The optional physics folder was omitted because drifting navigation targets would impede precise research tasks.

## Checks

- Production frontend build passed.
- Backend suite: 518 passed, 34 skipped. Skips include opt-in database/provider checks; they are not claimed as passes.
- Explicit staging database suite: 6 passed, including account isolation, profile/membership/tasks, finding ownership and immutable server snapshots, source eligibility SQL and unauthenticated endpoint rejection. Test account/data changes rolled back.
- Existing frontend checks: clarification 7, sidebar/component 7, voice/streaming 16 passed.
- Isolated built-app browser checks cover desktop 1440x1000, tablet 834x1112, mobile 390x844; composer controls, Spotlight keyboard navigation, source preview/inspection, keyboard resizing, profile edits, tasks, finding save, report download, new workspace creation and direct-link reload. No runtime errors or horizontal overflow were recorded. See evidence/checks.json.
- Browser screenshots use explicitly labelled fixtures; they establish UI behavior, not legal accuracy or live provider availability.
- Impeccable screenshots additionally captured a frozen DOM of the actual built homepage. This supplement has no live React interactions; interaction checks run separately against the built app.
- Independent Impeccable finish reviewer requested four corrections; all were resolved, recaptured and given ship disposition. See finish-review.md.
- The documenter wrote DESIGN.md and .impeccable/design.json before its usage limit interrupted the final response. Parent validated both artifacts and completed the final documentation check.

## Data and deployment

Four additive research tables were applied only to Supabase staging raduqtmoskgtedxikbgp. RLS is enabled and Data API grants revoked. Backend queries verify ownership, and client-supplied finding content is rejected. No production migration, service configuration or branch changes are authorized.

Only codex/stage1-foundation is pushed and only existing Render ipshakti-staging is deployed. scripts/render_staging.py verifies service ID, workspace, name and branch before triggering a deployment. scripts/verify_native_staging.py verifies health, new assets, staging auth configuration and unauthenticated API boundaries without logging credentials.

## Practical limits

- Workspaces are private; teammate collaboration is outside this release.
- Reports are current exports, not immutable signed reports. PDF is available through the browser print flow for exported HTML.
- Action plans are user-maintained; a checked task never means legal clearance.
- Profiles persist. The three established product facts seed new workspace conversations; the explicit Use product brief action inserts additional profile text into the editable question.
- Lists are bounded at 200 workspaces/findings/conversations. Workspace summaries inspect the most recent 100 saved responses and retain unresolved outcomes per response; later answers never silently close earlier questions. Source inspection returns at most 200 eligible passages per source. These bounds do not claim complete regulatory coverage.
- Saved old responses lack historical stage telemetry; the trace says so and shows only available returned metadata.
- Physical microphones, actual OAuth sign-in on each device and new live-model answers were not exercised by fixture browser checks. Existing integration tests and endpoint checks do not substitute for those tests.
- Pre-existing home-fit CSS remains intact in research-workspace.css and its original patch is archived here. The replacement stylesheet provides its own short-desktop-height treatment. Unrelated installed skills, hooks and ignore configuration remain untouched.

## Deployed result

Render deployment dep-dcdakhpksfps739un920 is live for application commit 5ecf4f19287f387836aabd419b79a6e2fb1259a2. Deployed health and new bundle markers passed. Source inventory is available; all tested private research routes reject requests without a signed-in user. The deployed sign-in page rendered at desktop and mobile widths with no runtime errors or horizontal overflow. Full authenticated research interactions were verified in isolated built-app fixtures and rollback-only staging database tests, not through a live user's session.

The Render plugin was used to confirm the existing staging service, then became unavailable in the tool inventory. The existing guarded Render API script completed deployment using the privately saved key. No production changes were made.
