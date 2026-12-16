# Assessment A — refinement design review

Independent design assessment, 2026-12-10. No detector output consumed. Target: `frontend/src/App.tsx`, `frontend/src/native-workspace.css`, with responsible supporting components inspected. This is Assessment A within the parent's two-reviewer critique, not a standalone complete critique run.

## Evidence and limits

Viewed desktop-home, desktop-conversation, desktop-conversation-dark, desktop-inspector, mobile-home, mobile-conversation and mobile-inspector in `planning/native-rebuild/evidence/`. These are isolated UI fixtures: their source claims, dates, saved state and demonstration account establish visual behavior only. They do not prove production retrieval accuracy, ownership, successful integrations or backend persistence. CSS and current components agree with the large frame, tint and message hierarchy visible in these captures. Clarification observations are source-based; no clarification screenshot was supplied.

Compared `origin/main` App.tsx, styles.css and research-workspace.css read-only. The original used neutral monochrome tokens, Inter declarations and a tighter research workspace. Its behavior remains the preservation baseline; the current workspace and orb remain the refinement baseline. A live production comparison was attempted without authentication or writes: CUA reported local browser access unavailable, and a web open of https://ipshakti.onrender.com was inaccessible. Production was not changed. No local server started. No ignore file was found.

The latest user brief overrides the older DESIGN.md system typography and tinted palette. No recommendation here removes the orb, workspaces, Source Library, Saved Findings, Reports, Spotlight, evidence or integrations.

## Design specificity verdict

Partly specific, with a credible product workflow under a generic assistant shell. Inspectable numbered evidence, source limitations, product context and a private research workspace are distinctly useful to IPShakti. The orb and original wordmark give continuity. Large floating rounded panels, blue selection blocks and an oversized question headline could transfer to many assistants unchanged. Refinement should restore a continuous, neutral working surface and conversational role distinction, while preserving the product-specific evidence structure. An Operate/Read surface earns character through precise research hierarchy rather than additional decoration.

## Nielsen heuristic scores

Scores describe the inspected scope, not unobserved service reliability. Total: **27/40**. No P0 demonstrated.

| Heuristic | Score | Evidence | Next point |
|---|---:|---|---|
| Visibility of system status | 3 | Research trace, progress, recording status and saved-finding feedback exist. A selected saved icon is visually very small. | F8 → 4 within inspected flow; async completeness still requires runtime evidence. |
| Match with real world | 3 | Product context and source names are natural; a user's utterance looks like an editorial title. | F5 → 4. |
| User control and freedom | 3 | Inspector close, question dismiss/Escape and return to input are implemented. Nested navigation scrolling weakens navigation control on short windows. | F2 → 4 within inspected navigation. |
| Consistency and standards | 2 | Neutral original tokens and current tinted native overrides disagree; user messages abandon conversation conventions; Latin type depends on OS. | F3, F4, F5 → 3. |
| Error prevention | 3 | Source/approval distinctions, input constraints, busy disabling and explicit brief insertion support careful use. Mobile hides the confidentiality reminder. | F9 → 4 for inspected input surface; actual destructive/persistence paths remain unverified. |
| Recognition rather than recall | 3 | Labeled navigation and citations are visible; icon-only paragraph actions and collapse symbol require learning. | F7, F8 → 4 within inspected surface. |
| Flexibility and efficiency | 3 | Spotlight accelerator, pinned workspaces, voice and label entry are retained. Oversized navigation framing reduces usable reading room. | F1, F2 → 4 within inspected desktop geometry. |
| Aesthetic and minimalist design | 2 | Answers read cleanly, but the frame, inflated question and clarification wrapper compete with content. | F1, F5, F6 → 3. |
| Error recognition and recovery | 3 | Retry, recording alternatives, clipboard fallback and draft preservation are visible in source. Their notice density still shares the constrained composer region. | F6 → 4 for inspected clarification recovery context; integration failures require runtime evidence. |
| Help and documentation | 2 | Source limitations and task hints exist, but hidden desktop tooltips do not give equally discoverable mobile help. | F8, F9 → 3. |

## Cognitive load

**Moderate: 3/8 checklist failures.** Single focus: fail (headline-sized user message and oversized shell compete with answer). Chunking: pass (four subject entries, concise answer sections). Grouping: pass (navigation, context and evidence are distinguishable). Visual hierarchy: fail (user question dominates the research answer). One thing at a time: pass (one adaptive question per step). Minimal choices: fail (five destinations plus Settings, Search and New research remain together; workspace tabs also expose eight choices). Working memory: pass (question and evidence remain attached to the answer). Progressive disclosure: pass (trace, context, source details and inspector reveal deeper material).

This is naturally complex research; it does not justify deleting destinations to satisfy a numerical rule. Compact navigation, one sidebar scroll and correct message hierarchy reduce extraneous effort without removing tools. Evidence inspection is useful germane load: users learn what a citation establishes. Preserve it.

## Emotional journey

Entry is calm and inviting: the orb, recognizable brand and clear composer reduce hesitation. On mobile, the hero and four tiles consume most of the first screen; returning research falls below the fold. Submission currently elevates the user's question into a large title, which feels like a new document rather than a continuing exchange. The strongest moment is opening evidence beside the answer: official-source access and explicit limitations support measured confidence. Mobile inspection appropriately concentrates attention on one passage. The valley is clarification: a separate titled wrapper, progress, question heading and composer stack can make a short follow-up feel like a form interruption. The end is responsibly cautious; saved-finding feedback confirms retention without claiming eligibility. Retain that distinction and make mobile confidentiality equally visible.

## Strengths to preserve

1. A readable left-aligned answer with paragraph-level citations, saved findings and direct original-document access makes research inspectable.
2. The workspace hierarchy connects conversations, product context, evidence, findings, actions and reports without replacing existing research inputs.
3. The orb, wordmark, restrained answer formatting, mobile inspector close affordance and reduced-motion handling provide continuity and useful care.

## Individual findings

| ID | Priority | Heuristic | Location | Defect and scoped fix |
|---|---|---|---|---|
| F1 | P2 | Minimalism / efficiency | native-workspace.css `.native-app`, `.sidebar`, `.main-panel`, `.native-inspector`; App.tsx main `marginRight` | The 14px viewport padding and gaps plus 24px shell radii make the app float in three cards and consume reading room. Remove outer viewport padding/gaps and shell rounding/shadows; align sidebar, reading surface and desktop inspector edge to edge. Update the JS inspector gutter together with CSS so a residual 16px gap cannot remain. Keep internal content spacing and distinct reading width. |
| F2 | P2 | Control / efficiency | native-workspace.css `.sidebar-inner`, `.native-brand`, `.native-pinned`, `.native-account` | A padded brand region, 44px navigation rows and 24px pinned margin make the sidebar tall; pinned alone owns `flex:1; overflow:auto`. With many pins or short height, only the pin region scrolls and fixed chrome crowds it. Make one sidebar content region own vertical scrolling, remove the nested pinned scroll, tighten noninteractive spacing and retain comfortable target sizes/account access. Verify many pins and short desktop height. |
| F3 | P2 | Consistency | native-workspace.css root `--font-sans`; styles.css `[lang=hi],[lang=mr]`; main.tsx/index.html | Native CSS replaces Inter with an OS-specific Latin stack. No Inter asset import or font-face load appears in the inspected entry points. Hindi/Marathi language selectors replace the font for entire subtrees, including Latin runs. Load Inter explicitly and apply it consistently across root and portals; allow OS fallback per missing non-Latin glyph, rather than switching all Latin content by language. Verify actual loaded font and network delivery, not only the declaration. |
| F4 | P2 | Consistency / minimalism | native-workspace.css root and `.dark` token sets, composer border override, sidebar border | Dark capture is blue-charcoal rather than the requested true-black neutral layers; light sidebar/canvas are lavender-tinted. Map surfaces to #000/#0d0d0d/#171717/#262626, text to #f5f5f5/#a1a1a1, keep white light reading surface and a distinct neutral sidebar. Remove hardcoded tinted structural borders/overlays along with tokens. Preserve semantic controls and the orb; this is a palette correction, not a new identity. |
| F5 | P1 | Real-world match / minimalism | chat-answer.tsx:43; native-workspace.css `.user-message`, `.native-user-question` | User utterances render as full-width h2 headlines at 22px (19px mobile), ahead of left-aligned answers. A long prompt becomes the dominant document heading; the mobile capture spends four lines before research begins. Render user content as a normal paragraph in a contained right-aligned message with a bounded responsive width and ordinary text sizing; keep assistant answers left-aligned as readable documents. Preserve multiline and long-token wrapping. |
| F6 | P2 | Minimalism / recovery | App.tsx clarification mount; clarification-panel.tsx heading; adaptive-questions.tsx question heading; styles.css question panel | Product clarification stacks a separate h2 introduction, explanatory sentence, progress and h3 question inside the composer region. The wrapper makes a small Q/A look like a separate document section and compresses reading space. Use a compact contextual question-and-answer treatment with one prominent actual question, retain progress, Not sure, custom answer, Back, draft preservation and dismiss/Escape. Do not remove adaptive behavior. This finding is source-based, not screenshot-verified. |
| F7 | P3 | Recognition | research-platform.tsx:19 | The sidebar-collapse action uses SlidersHorizontal, conventionally associated with settings or filters; its visible glyph does not explain collapsing navigation. Reuse a panel-collapse glyph while retaining its accessible name and keyboard activation. |
| F8 | P2 | Recognition / help / status | native-workspace.css `.native-save-finding`, `.citation-number`; chat-answer.tsx paragraph action group | Numbered citations and 28px save-finding buttons are small beside continuous prose; the mobile screenshot exposes speaker and check glyphs without visible labels. Small adjacent targets make deliberate source review/saving harder, and desktop tooltip discovery does not transfer well to touch. Enlarge the interactive hit area without enlarging glyphs, preserve readable separation, and supply discoverable touch/context labels plus an announced save confirmation. Existing accessible names should be retained. |
| F9 | P2 | Error prevention / help | native-workspace.css mobile `.privacy-hint { display:none }`; App.tsx composer | Mobile removes the specific confidential-formula reminder while retaining only the legal-advice disclaimer. These explain different decisions. A product maker using the mobile question/voice entry loses guidance about what to include before sending. Keep one compact confidentiality hint available near mobile input; preserve voice transmission notices and do not imply that a private workspace makes disclosure harmless. |

Priorities: P0 0; P1 1; P2 7; P3 1. F1–F6 are direct refinement acceptance issues; F7–F9 are narrow supporting observations, not authorization to expand the product.

## Persona flags

**Alex, impatient power user:** Can find Search/Spotlight immediately and resume pinned research. Short windows and long pinned lists expose the isolated scroll problem (F2); the oversized shell and large user turn waste working room (F1/F5). Preserve keyboard shortcuts and every destination.

**Sam, keyboard/low-vision user:** Visible focus outlines, accessible action names and reduced-motion support are good foundations. h2 user utterances pollute the document outline (F5); small adjacent evidence/save targets weaken magnified and motor-impaired use (F8). Font fallback must preserve Latin consistency without sacrificing non-Latin readability (F3). Full screen-reader behavior was not exercised.

**Casey, distracted mobile user:** Bottom composer and modal source inspection support short bursts. Large question text delays the answer (F5), icon-only paragraph controls need careful tapping (F8), and the mobile-specific loss of confidentiality guidance affects input choices (F9).

**Meera, small product maker** (derived from PRODUCT.md Users and Workflows): Compares formulation wording against a recipe passage and returns to her private workspace. The product should never let save/check visuals resemble product approval. Current source limitations and explicit non-approval copy help; keep them. Compact clarification must preserve Not sure and custom input so she is not pressured to guess (F6).

**Arun, evidence-focused researcher** (same product context): Reads the answer, opens the cited passage, checks version and returns to write a finding. Side-by-side evidence is the strongest workflow. Preserve passage metadata and direct official links while reducing structural chrome (F1); distinguish his quoted question from researched output (F5).

## Questions for parent synthesis

1. When the answer is the research artifact, why should the user's prompt remain its largest heading?
2. Can a user who has never saved a finding distinguish “retained with evidence” from “verified as approved” without opening another panel?
3. Does compactness mean reduced empty chrome while keeping usable touch targets, or is there an intended dense desktop mode?

Questions skipped: delegated run. Parent owns the final user questions and full two-assessment synthesis.
