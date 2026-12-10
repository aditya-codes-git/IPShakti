# Assessment B — detector and browser evidence

Method: isolated Assessment B; no Assessment A output read. Targets: `frontend/src/App.tsx`, `frontend/src/components/chat-answer.tsx`. Read-only assessment; UI source was not edited. Review began against the baseline before the parent's refinement edits.

## Deterministic findings

Executed exactly one scoped scan:

`.agents/skills/impeccable/scripts/impeccable.cmd detect --json frontend/src/App.tsx frontend/src/components/chat-answer.tsx`

JSON: `[]`. Primary count: **0**. Advisory count: **0**. No rule names or locations returned. Saved raw output: `planning/refinement-20261210/detector.json`.

This means only that the two markup files yielded no detectable patterns. It does not judge CSS layout, shell density, font loading, surface hue, or visual hierarchy. No repository-wide scan was performed. No detector findings are attributed to this session. `.impeccable/critique/ignore.md` was absent; project detector config was honored, including the existing user-directed Inter waiver. No false positives to classify.

## Baseline browser evidence

Reviewed existing `planning/native-rebuild/evidence/desktop-conversation.png`, `desktop-conversation-dark.png`, and `mobile-conversation.png` (1440×1000 desktop, 390×844 phone). Existing `checks.json` records isolated built-app API/auth fixtures, visible send/voice/upload controls, no horizontal overflow, and no runtime errors. These are prior proof, not freshly run checks.

- The question reads as a page heading, not a conversational message: baseline markup uses `h2.native-user-question`; baseline CSS sets 22px desktop / 19px mobile, 550 weight, and overrides the right alignment with block display. It consumes roughly four lines above the answer on phone. The production `origin/main` component has `div.user-bubble > p` within a right-aligned user-message instead.
- Shell baseline uses 14px external padding plus 14px panel gap, two independently rounded 24px panels, and shadows. Header is 76px. Sidebar navigation rows are at least 44px plus 4px gaps, with brand/search/pinned margins consuming much of its first screen. Only pinned content has its own scroll; broad short-viewport navigation coverage needs a fresh check.
- Dark baseline is visibly blue/indigo tinted: reading `#1c1d23`, sidebar `#242630dc`, hover `#343847`, border `#3b3e4b`. This corroborates the user's request for neutral surfaces independently of detector output.
- Inter is declared in base `styles.css` and installed as `@fontsource-variable/inter`, but baseline `main.tsx` imports no font asset and `native-workspace.css` overrides `--font-sans` with Apple/Segoe system fonts. Baseline dist has five JS/CSS files and no woff2. Inter was not actually loaded.
- Existing source/answer features are visibly present: inline citations, paragraph audio, save finding, PDF links, sources disclosure, copy/full-answer audio, research trace, jurisdiction/language controls, and contextual composer. Keep these while compacting presentation.

Baseline build file sizes (uncompressed existing dist; not a fresh build): app JS 457,139 bytes; motion JS 151,350; React JS 185,861; UI JS 124,844; CSS 113,362. This is only a reference for the parent's later build/font comparison.

## Remote reference capture

Temporary capture script: `tmp/refinement-reference-capture.mjs`, adapted from the isolated browser harness without editing its tracked source. Remote reference output is confined to `planning/refinement-20261210/reference/` after correcting the initial adaptation. No OAuth sign-in or actual user/provider calls are performed; authenticated app views use intercepted auth/API fixtures with actual remote assets.

Initial sandboxed Edge launch failed at startup (crashpad pipe ended); escalated headless Edge launch was approved. Production initially showed Render's cold-start screen rather than the app, so early production PNGs are **not valid product visual references**. Staging sign-in was captured from its live remote assets after passing the existing access gate. Capture completion and app-state readiness are tracked separately in `reference/capture.json` when available.

## Verification gaps and run notes

- No in-page detector overlay was injected and no user-visible overlay is claimed. No Impeccable live server was started; cleanup is not applicable.
- No native browser interaction or user account session was used. Headless fixture screenshots are the fallback signal.
- No remote signed-in user or provider behavior is verified.
- Existing images are baseline evidence; parent is responsible for current post-refinement light/dark, mobile, sidebar-overflow, clarification Q/A, Inter network/font, and feature checks.
- Parent edits began during this assessment, so later source reads should not be mistaken for baseline source snapshots. The single deterministic scan occurred before those edits and is intentionally not repeated.
- An initial temporary-script adaptation accidentally retained the original harness body and refreshed `planning/native-rebuild/evidence/desktop-home.png` with the same baseline app (89,409 bytes), then failed on a relocated temporary path. No UI source changed. Parent was notified; prior release evidence was not touched again after correction.

Questions skipped: delegated run.

## Completed staging capture

`reference/capture.json` confirms live staging asset `https://ipshakti-staging.onrender.com/assets/index-CUEk0Ys5.js`. `staging-live-signin.png`, `staging-remote-assets-fixture-light.png`, and `staging-remote-assets-fixture-dark.png` are valid remote-asset captures. Authenticated fixture question visible: 1. Browser page errors: none. Computed body font: `-apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif`. The staging conversation screenshot reproduces the baseline oversized question, independent rounded shell panels and system-font typography. These use test data; they are not actual signed-in account captures.

## Completed production capture

The warmer retry succeeded. `reference/production-retry.json` confirms actual live production asset `https://ipshakti.onrender.com/assets/index-CrP_IWp6.js`, title `IPShakti · Ayurveda innovation guidance`, authenticated fixture question visible: 1, and no page errors. The production PNG paths were overwritten with valid app captures after the cold-start attempt; `production-live-signin.png` and `production-remote-assets-fixture-light.png` now show the actual production UI. Computed font stack: `"Inter Variable", Inter, sans-serif`; this proves declared/computed family only, not font-face network loading. Production source structure (origin/main) retains right-aligned bubble markup. Both actual remote versions are now available as valid comparisons with identical synthetic conversation data.

Capture process exited and browser/server cleanup ran. Temporary capture scripts remain in tmp for reproducibility; no persistent live server is running.
