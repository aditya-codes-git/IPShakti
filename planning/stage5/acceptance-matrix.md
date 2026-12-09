# Phase 4/5 acceptance matrix

Automated engine/API checks are separate from physical interaction. Browser automation was not used, following the user's instruction.

## Named release targets

| Target | Version/model | Physical status |
| --- | --- | --- |
| Windows Chrome | Record actual version and microphone | Pending |
| Windows Edge | Record actual version and microphone | Pending |
| Android Chrome | Record phone model and browser version | Pending |
| iPhone Safari | Record phone model and iOS version | Pending |

Run each case on each target. Record date, device, network, result and request ID. Do not mark physical checks passed from unit tests.

| Case | Expected outcome | Engineering evidence | Physical status |
| --- | --- | --- | --- |
| Microphone allowed | Record, Stop, review/edit transcript, send | Real Whisper synthetic-audio check; lifecycle tests | Pending |
| Denied/pending/busy microphone | Recovery message; typed text retained; no stray recorder | Engine tests | Pending |
| Silence/background noise | No silently sent question; unclear wording remains editable | Silence/uncertainty tests | Pending |
| Headset disconnect | Release tracks and recover to typing | Engine disconnect test | Pending |
| Legal/botanical words | Check Section 3(p), PCT, tulsi and ashwagandha before sending | Synthetic English only; no entity-accuracy certification | Pending |
| Hindi/Marathi/code-switching | Inspect negations, references and names; faithful text answer | Existing engineering checks; native review pending | Pending |
| Long English speech | All paragraphs in order; no repetition or stalled final segment | Queue/replay/cancellation tests | Pending |
| Pause/resume/Stop | No doubled playback; Stop works during preparation/decoding | Player tests | Pending |
| Paragraph/replay | Selected paragraph only; bounded unchanged replay cache | Owned server selection/player tests | Pending |
| Spoken content | No status, source cards, disclaimer or footer | Speech-content tests | Pending |
| Account change | Playback stops; decoded cache clears | Account-bound lifecycle and ownership tests | Pending |
| Label photo | Inspect region against original text; correct mistakes | Real five-region synthetic-image check | Pending |
| Unreadable/back panel missing | Unknown/missing evidence, never a verified licence or compliant result | Media/label tests | Pending |
| Search/rename/pin/reopen | Persist own chats; manual title survives generated-title completion | Staging DB tests | Pending |
| Conversation follow-ups | Original/meaning/verification chain, `why`, corrections and product switch | Real streamed chain/context tests | Pending |
| Interrupted network/retry | No unverified partial claims; reopen saved result | Stream interruption tests | Pending |
| Keyboard/screen reader | Reach tools; return focus; close menus/dialogs correctly | Labelled markup/focus implementation | Pending |
| 200% zoom/mobile keyboard | Usable composer/tools; conversation area scrolls | Responsive implementation/build only | Pending |
| Reduced motion/dark theme | Usable controls without animation | Motion preference handling | Pending |

## External quality gates

- Independent legal review: **unreviewed**. Review applicability, exceptions, false refusals and incomplete compound answers.
- Hindi/Marathi native legal review: **unreviewed**. Fixtures/glossary aids are not approval.
- Approved label rule pack: **not selected**. Current findings are source guidance.
- Device/network first-audible and full-playback p50/p95: **not measured**. API round-trip is not an acoustic measurement.
- Signed-in deployed end-to-end acceptance: **pending**. Local test-auth overrides are not that proof.

Production promotion requires recorded acceptance results, not merely feature buttons or passing unit tests.
