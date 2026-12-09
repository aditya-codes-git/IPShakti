# Sidebar and product identity refresh

- Expanded navigation is 280px (260px on narrower desktop screens); collapse leaves a usable 64px icon rail.
- Brand, new-chat/source tools and account access remain fixed. Only the saved-conversation region scrolls.
- The scroll region now reaches the sidebar edge instead of inheriting the old 16px container inset.
  Its thumb is thin, subdued and visible on hover/keyboard interaction; native scrollbar buttons are suppressed where supported.
- Pinned and recent chats have separate sections. Redundant conversation icons and the Workspace heading are removed.
- Search opens from the header/rail and can be closed with Escape. Opening a saved chat, rename/pin/delete,
  loading more chats, source review permissions and account settings keep their existing handlers.
- Expanded and collapsed controls use separate inert/ARIA boundaries; the whole collapsed sidebar is no longer disabled.
- The mobile sheet retains expanded navigation, with its own close control and existing account safe-area spacing.

The original generated shield/ribbon/leaf mark replaces the generic leaf in navigation and sign-in branding.
The production transparent asset is ~13KB and inverts to white in dark mode; the browser gets a 64px PNG favicon.
The original master is retained under `assets/branding`. No new frontend dependency or model/API usage is needed at runtime.

Validation: production frontend build; four sidebar/branding rendered-markup checks; seven question UI checks;
16 existing voice/chat regression checks. No browser was used. These tests do not prove physical-device or signed-in visual rendering.
The actual scroller alignment and mobile/desktop focus behaviour should also be checked manually in the deployed app.

No backend, database, authentication protocol or answer-generation changes are part of this release.

Release commit `5cea8d997b44f564a49e8cb2ce850d61307171d4` is live on staging and production.
Production checks confirmed the new sidebar bundle, byte-matching logo/favicon PNGs, and the retained
`product_context_v1` clarification gate. Deployment receipt: `sidebar-deployment.json`.
