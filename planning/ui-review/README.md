# Responsive research workspace review

Implemented locally on 10 December 2026. **Not pushed or deployed.**

## Screenshots of the implemented UI

These are screenshots of the actual production frontend build in headless Edge,
not generated mockups. The account, conversations, sources and answer content are
isolated test fixtures. The displayed **5 documents / 42 passages** deliberately
demonstrate dynamic inventory values; they are not the production corpus count.

| Screen | Desktop | Mobile |
| --- | --- | --- |
| Home | [1440 × 900](desktop-home.png) | [390 × 844](mobile-home.png) |
| Chat | [1440 × 900](desktop-chat.png) | [390 × 844](mobile-chat.png) |

- [Dark desktop chat](desktop-chat-dark.png)
- [Mobile source bottom sheet](mobile-evidence.png)
- [Inline clarification panel](mobile-clarification.png)
- [320px chat](width-320.png), [768px chat](width-768.png), [1024px chat](width-1024.png)
- [Browser check results](checks.json)

## Design and implementation

Applied the user-approved home/chat mockups and the requested Anthropic
`frontend-design` skill, installed into the local Codex skills directory.

- Inter remains the only type family. White `#ffffff`, text `#171717`, sidebar
  `#fafafa`, muted surface `#f4f4f4`, secondary text `#666666`, border `#e7e7e7`.
  Existing dark-theme tokens remain in use.
- A left-aligned research heading and immediately usable composer replace the
  centered greeting. Actual recent conversations and official-source inventory
  occupy separate areas. An empty account gets useful starting questions.
- A narrow sidebar retains chat search, pin/rename/delete, account settings,
  source library, conditional admin tools and the animated 64px collapsed rail.
- Desktop chat has a restrained reading column and a dismissible evidence rail.
  It selects actual response evidence and displays a supporting quote only when
  that exact quote occurs in the selected source text. Existing detailed source
  inspection and full-document links remain accessible.
- Mobile uses a navigation drawer, persistent touch-friendly composer tools and
  a source bottom sheet. The body does not become a second conversation scroller.
- Product context shows supplied facts, without inferring a product name or an
  approval decision. The existing clarification panel remains inline above the
  composer, retaining choices, typing, uncertainty and draft navigation.
- Sidebar/evidence transitions use the existing motion timing. Word reveal,
  progressive response extras, circular theme transition and reduced-motion
  support remain. Evidence waits until the latest response reveal finishes.
- Source totals come from `/api/sources`; duplicate source URLs are counted once.
  No sample answers, fake counts or fixed recipe claims were added to the app.

Primary files:

- `frontend/src/components/research-workspace.tsx`: home, context and evidence views.
- `frontend/src/research-workspace.css`: scoped responsive layout and styling.
- `frontend/src/App.tsx`: layout composition; original request and media handlers reused.
- `frontend/src/components/chat-answer.tsx`: completion notification for evidence reveal.

## Verification

| Check | Result |
| --- | --- |
| TypeScript + Vite production build | Passed |
| Question UI tests | 7 passed |
| Sidebar/workspace tests | 7 passed |
| Voice, stream, playback and phase-5 tests | 16 passed |
| Isolated browser checks | 16 recorded checks passed; no runtime errors |
| Widths checked | 320, 390, 768, 1024, 1280 and 1440px |

Browser checks cover home inventory deduplication, recent chat restoration, sidebar
collapse/expand, evidence selection/hide/show, source drawer, dark mode, label and
settings dialogs, mobile navigation, language selection, persistent media tools,
two-question clarification submission with its original turn reference, and
progressive reveal with standard and reduced motion.

The browser harness blocks external network calls and mocks all API/auth calls.
It does **not** prove production authentication, live model quality, microphone
permissions on a physical device, audio playback or a mobile soft keyboard.
Existing voice/stream behavior is additionally covered by the unit tests above.
No backend code, schema, provider configuration or deployment was changed by this UI work.

## Reproduce locally

From the repository root:

```powershell
npm --prefix frontend run build
npm --prefix frontend run test:questions
npm --prefix frontend run test:sidebar
npm --prefix frontend run test:voice
npm install --prefix tmp/ui-proof --no-save playwright
node frontend/tests/workspace-browser.mjs
```

The screenshot harness starts its own temporary loopback server for the built
frontend and uses an isolated headless Edge profile. It never uses a personal
browser profile. Override `EDGE_PATH` if Edge is installed somewhere else.
Temporary tooling is under ignored `tmp/`; application dependencies are unchanged.

For an interactive local preview, run `npm --prefix frontend run dev` alongside
the project's usual local backend. Live behavior still depends on that backend
and its environment configuration. Render release awaits the user's approval.
