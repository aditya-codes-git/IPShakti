# Subtle conversation tint

The user selected Main conversation background. Light conversation panes now use #f8faff, a faint cool-blue tint. Home and other destinations retain their previous surfaces; composer and evidence stay independently neutral. Dark conversation remains black.

The change is scoped by the current conversation destination, not by retained turn history. Frontend build and full responsive browser fixtures passed, including exact computed conversation/home/dark colors, media controls, evidence and workspace interactions. Screenshots use isolated test data. No backend or production changes.
